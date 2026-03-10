from watchdog.observers import Observer
from watchdog.events import *
from watchdog.utils.dirsnapshot import DirectorySnapshot, DirectorySnapshotDiff

from .dao import ImageInfoDao, TaskDao, UserDao
from .tasks import async_inference_new_task, high_priority_task
from .config import AUTO_DETECTION_TASK_PATH, IMAGE_FORMAT, INFER_BASE_DIR, AUTO_DETECTION_TASK_INPUT_MODE, SAT_CONFIG_MAP, SAT_CONFIG_MAP
from .code.viewer.GetImageInfo import TiffDataset
import threading
import time
import pathlib
#import xmltodict
#from osgeo import gdal
from datetime import datetime
import os
import traceback
os.environ["CUDA_VISIBLE_DEVICES"] = "0,1"

# 文件事件类
class FileEventHandler(FileSystemEventHandler):
    def __init__(self, aim_path, snap_time=0.2, file_format='.xml'):
        FileSystemEventHandler.__init__(self)
        self.aim_path = aim_path
        self.timer = None
        self.snap_time = snap_time
        self.snapshot = DirectorySnapshot(self.aim_path)
        self.file_format = file_format

    def on_any_event(self, event):
        if self.timer:
            self.timer.cancel()

        self.timer = threading.Timer(self.snap_time, self.checkSnapshot)
        self.timer.start()

    def checkSnapshot(self):
        snapshot = DirectorySnapshot(self.aim_path)
        diff = DirectorySnapshotDiff(self.snapshot, snapshot)
        self.snapshot = snapshot
        self.timer = None

        print("监测到文件更新:", diff.files_created)
        # 若存在文件改变
        if len(diff.files_created) >= 0:
            # 只读取改变的xml（之后可改为图片？）
            created_files = diff.files_created
            # created_files = [x for x in diff.files_created if x.endswith(self.file_format)]
            auto_detection_work = AutoDetectionWork(input_files=created_files)
            print('启动任务')
            auto_detection_work.run()


class AutoDetectionWork(object):
    def __init__(self, input_files, task_input_mode=AUTO_DETECTION_TASK_INPUT_MODE, available_threshold=0.5):
        self.input_files = input_files
        self.imageInfoDao = ImageInfoDao()
        self.taskDao = TaskDao()
        self.task_input_mode = task_input_mode
        self.available_threshold = available_threshold

    def read_task_from_xml(self, xml_path):
        task_info = dict()
        image_path_list = []
        with open(xml_path, encoding='utf-8') as fd:  # 将XML文件装载到dict里面
            task_xml = xmltodict.parse(fd.read())['Params']
            # TODO:XML里还是没给任务id？
            task_info['identifier'] = task_xml['TaskID'] # 'image_detection_{}'.format(time.time())
            task_info['name'] = task_xml['TaskType']
            task_info['category'] = 'detection'
            task_info['user'] = task_xml['user']
            # task_info['info'] = '接收到检测识别任务'

            # 读取图像列表
            image_path_list = task_xml['InputImages']['InputImage']
            if not isinstance(image_path_list, list):
                image_path_list = [image_path_list]

        return task_info, image_path_list

    def read_image_info(self, image_path):
        image_info = dict()
        print(image_path)
        xml_path = pathlib.Path(image_path).with_suffix('.meta.xml')
        # TODO:待补充
        if xml_path.exists():
            with open(xml_path, encoding='utf-8') as fd:  # 将XML文件装载到dict里面
                doc = xmltodict.parse(fd.read())
        else:
            print('read_image_info open image')
            dataset = gdal.Open(image_path)
            image_info['image_width'] = dataset.RasterXSize
            image_info['im_height'] = dataset.RasterYSize
            # 从图像名读取卫星名:格式固定为XX_...
            filename = pathlib.Path(image_path).stem
            sat_type = filename.split('_')[0]
            sensor_type = filename.split('_')[0]

            image_info['sat_type'] = sat_type
            image_info['sensor_type'] = sensor_type
            image_info['filename'] = filename
            image_info['path'] = image_path
            # test
            # image_info['task_user'] = "test2"
            print('read_image_info close')
        return image_info


    # 启动一个检测识别任务
    def start_a_task(self, task_info, image_path_list):
        # 固定用户
        userDao = UserDao()
        user = userDao.find_one(dict(name=task_info['user']))
        task_info['task_user_id'] = user.id
        task_info['task_user'] = user
        print('image_path_list', image_path_list)
        # 图像信息列表
        image_info_list = []
        for image_path in image_path_list:
            # 判断图像是否已经检测过
            # image = self.imageInfoDao.find_one(dict(path=image_path, is_detected=False))
            # print('is image detected', image)
            # if image is None:
            #     # TODO: get image_info
            #     image_info = self.read_image_info(image_path=image_path)
            #     image_info_list.append(image_info)
            if not os.path.exists(image_path):
                print("不存图像")
                print(image_path)
                task_info['detection_filename'] = pathlib.Path(image_path).stem
                task_info['info'] = "任务图像路径不存在:{}".format(pathlib.Path(image_path).stem)
                task_info['status'] = 'FAILURE'
                sub_task = self.taskDao.create(task_info)
                self.taskDao.save(sub_task)
                continue

            try:
                image_info = self.read_image_info(image_path=image_path)
            except Exception as e:
                traceback.print_exc()
                task_info['detection_filename'] = pathlib.Path(image_path).stem
                task_info['info'] = "任务图像读取异常"
                task_info['status'] = 'FAILURE'
                sub_task = self.taskDao.create(task_info)
                self.taskDao.save(sub_task)
                continue

            print(SAT_CONFIG_MAP.keys())
            print(image_info['sat_type'])

            # if image_info['sat_type'] not in SAT_CONFIG_MAP.keys():
            #     task_info['detection_filename'] = image_info['filename']
            #     task_info['info'] = f"任务图像卫星型号不支持!"
            #     task_info['status'] = 'FAILURE'
            #     sub_task = self.taskDao.create(task_info)
            #     self.taskDao.save(sub_task)
            #     continue

            image_info_list.append(image_info)
        print('image_info_list', image_info_list)
        # 若未检测图像数大于0

        # 待检测的图片列表，若当前任务号已经检测过，把之前在该任务号中已经检测成功的排除掉
        remain_image_info_list = []
        # 任务中成功检测的图片名字列表
        task_success_filename_list = []
        if len(image_info_list) > 0:
            tasks = self.taskDao.find_all(dict(identifier=task_info['identifier']))
            if tasks is not None:
                for task in tasks:
                    if task.status == "SUCCESS":
                        task_success_filename_list.append(task.detection_filename)

            # 把未成功检测的图片添加到remain_image_info_list中
            for image_info in image_info_list:
                if image_info['filename'] not in task_success_filename_list:
                    remain_image_info_list.append(image_info)

        if len(remain_image_info_list):
            # 对未检测的图片进行检测
            for index, image_info in enumerate(remain_image_info_list):
                sub_task = self.taskDao.find_one(dict(identifier=task_info['identifier'], detection_filename=image_info['filename']))

                # 当该图片在该任务号中未被检测时
                if sub_task is None:
                    task_info['detection_filename'] = image_info['filename']
                    # task_info['task_user_id'] = image_info['task_user_id']
                    task_info['info'] = "第{}/{}张图片正在准备检测".format(index + 1, len(remain_image_info_list))
                    task_info['status'] = "PENDING"
                    sub_task = self.taskDao.create(task_info)
                    self.taskDao.save(sub_task)
                # 当该图片在该任务号中虽然检测过，但是检测失败时
                elif sub_task.status == 'FAILURE':
                    sub_task.status = 'PENDING'
                    sub_task.info = '任务重新启动'
                    self.taskDao.save(sub_task)
                    print("重新检测任务")
                # 此时任务状态是PENDING以及STARTED状态
                else:
                    print("该识别号的该图片正在检测过程中")
                    continue
                data = dict(
                    image_info=image_info,
                    cur_index=index,
                    all_image_nums=len(remain_image_info_list),
                )
                high_priority_task(async_inference_new_task, args=(data, sub_task.id), countdown=15 * index,
                                   retry_backoff=True,  retry_kwargs = {'max_retries': 0})
                print("第{}/{}张图片正在准备检测".format(index + 1, len(remain_image_info_list)))

    def run(self):
        # 提取图像信息，判断是否已经检测过
        # TODO: 从xml里读图像地址+任务类型？同时输入两个xml情况
        image_path_list = []
        task_info = dict()

        if self.task_input_mode == 'xml':
            print('输入为任务xml....')
            task_xml_list = [x for x in self.input_files if pathlib.Path(x).suffix == '.xml']
            for xml_path in task_xml_list:
                try:
                    task_info, image_path_list = self.read_task_from_xml(xml_path=xml_path)
                except Exception as e:
                    print('read task-xml [{}] error: {}'.format(xml_path, e))
                    continue
                else:
                    print('start a task')
                    self.start_a_task(task_info=task_info,
                                      image_path_list=image_path_list)

        elif self.task_input_mode == 'image':
            print('输入为图像....')
            image_path_list = [x for x in self.input_files if pathlib.Path(x).suffix in IMAGE_FORMAT]

            task_info = dict(
                identifier='ship_detection_{}'.format(int(time.time())),
                name='舰船目标检测识别',
                category='detection',
            )
            self.start_a_task(task_info=task_info, image_path_list=image_path_list)
        else:
            raise '不支持其他模式（只支持输入文件夹中为图像或者任务xml）'


class DirMonitor(object):
    """文件夹监视类"""

    def __init__(self, aim_path):
        """构造函数"""

        self.aim_path = aim_path
        self.observer = Observer()

    def start(self):
        """启动"""

        event_handler = FileEventHandler(self.aim_path)
        self.observer.schedule(event_handler, self.aim_path, True)
        self.observer.start()

    def stop(self):
        """停止"""

        self.observer.stop()

    def join(self):
        self.observer.join()

if __name__ == "__main__":
    monitor = DirMonitor(AUTO_DETECTION_TASK_PATH)
    monitor.start()
    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        monitor.stop()
        monitor.join()
