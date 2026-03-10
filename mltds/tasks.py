from __future__ import absolute_import
from PIL.Image import NONE
from celery import shared_task, task
from celery.app.task import Task
from datetime import datetime
from torch.cuda import set_device, current_device
from .dao import TaskDao, ObjectInfoDao, ImageInfoDao, SampleInfoDao, HistoryActivityInfoDao
from .utils import get_path_name_ext
from .code.detection.inference_model import DetectorModel, make_dir
from .code.detection.tools import cfgs_utils
from .code.classification.inference_class import InferClassModel
from .code.preprocess.classification_preprocess import classification_preprocess_api
from .code.preprocess.detection_preprocess import detection_preprocess_api
from .config import SAMPLE_CONFIG_MAP, SAMPLE_INFO_SAVE_PATH
from .code.viewer.datatype_convert import DatatypeConvert
import json
from osgeo import gdal
from celery.contrib.methods import task_method


from multiprocessing import current_process
import multiprocessing as mp

import os
import time
import json
import numpy as np
import pynvml
import xmltodict
import pathlib
import traceback
sample_info_dao = SampleInfoDao()
image_dao = ImageInfoDao()
history_activity_info_dao = HistoryActivityInfoDao()



# # 自定义异步任务的回调函数（示例）
# class CallbackTaskExample(Task):
#     def on_success(self, retval, task_code, args, kwargs):
#         """[summary]
#
#         Args:
#             status ([str]): [SUCESS]
#             retval ([str]): [返回的结果]
#             task_code ([str]): [异步任务的celery-id号(对应数据库Task表的code)]
#             args ([list]): [异步函数的输入参数]
#             kwargs ([dict]): [异步函数的输入参数]
#             einfo ([]): [暂时用不到]
#         """
#         print('task success!')
#     def on_failure(self, exc, task_code, args, kwargs, einfo):
#         """[summary]
#
#         Args:
#             status ([str]): [SUCESS]
#             exc ([Exception]): [返回的错误]
#             task_code ([str]): [异步任务的celery-id号(对应数据库Task表的code)]
#             args ([list]): [异步函数的输入参数]
#             kwargs ([dict]): [异步函数的输入参数]
#             einfo ([]): [暂时用不到]
#         """
#         print('task failed!')
#     def on_retry(self, exc, task_code, args, kwargs, einfo):
#         pass
#     def after_return(self, status, retval, task_code, args, kwargs, einfo):
#         """[summary]
#
#         Args:
#             status ([str]): [SUCESS]
#             retval ([str/Exception]): [返回的结果/错误]
#             task_code ([str]): [异步任务的celery-id号(对应数据库Task表的code)]
#             args ([list]): [异步函数的输入参数]
#             kwargs ([dict]): [异步函数的输入参数]
#             einfo ([]): [暂时用不到]
#         """
#         pass

# 自定义异步任务的回调函数-------------------------------------------------------------
# 用途是可以定义异步任务结束（成功/失败）后的操作，之后也可以定义一些进阶比如重启任务之类的
# 之前的问题是我把最后更新数据库状态（success）写到任务执行过程async_inference_new_task中
# 而celery的异步任务结果在任务结束后才会存储（执行完async_inference_new_task），如果这样写的话回导致更新状态比存储结果早
# 从而导致前端有时查到数据库状态为success了但却取不到结果
class CallbackTask(Task):
    def on_success(self, retval, task_code, args, kwargs):
        """[summary]

        Args:
            status ([str]): [SUCESS]
            retval ([str]): [返回的结果]
            task_code ([str]): [异步任务的celery-id号(对应数据库Task表的code)]
            args ([list]): [异步函数的输入参数，固定为[data, task_id]]
            kwargs ([dict]): [异步函数的输入参数]
            einfo ([]): [暂时用不到]
        """
        print('task success!')
        pass
        # task_dao = TaskDao()
        # # task_id = kwargs['task_id']
        # task_id = args[1]
        # task = task_dao.find_one(dict(id=task_id))
        # task.status = 'SUCCESS'
        # task.progress = 100
        # task.update_time = datetime.now()
        # task_dao.save(task)
        
        
    def on_failure(self, exc, task_code, args, kwargs, einfo):
        """[summary]

        Args:
            status ([str]): [SUCESS]
            exc ([Exception]): [返回的错误]
            task_code ([str]): [异步任务的id号]
            args ([list]): [异步函数的输入参数，固定为[data, task_id]]
            kwargs ([dict]): [异步函数的输入参数]
            einfo ([]): [暂时用不到]
        """
        print('task failed!')
        task_dao = TaskDao()
        # task_id = kwargs['task_id']
        task_id = args[1]
        # print(task_id)
        task = task_dao.find_one(dict(id=task_id))
        task.status = 'FAILURE'
        task.update_time = datetime.now()
        task_dao.save(task)

# @task(base=CallbackTaskExample)
# def tmp_task(a, b, error=False):
#     if error:
#         raise Exception('error test')
#     else:
#         result = a + b
#         return json.dumps(dict(result=result))


def high_priority_task(func, args=None, kwargs=None, task_id=None, producer=None, link=None, link_error=None, **options):
    func.apply_async(args=args, kwargs=kwargs, task_id=task_id, producer=producer, link=link, link_error=link_error,
                     queue='high_priority', **options)


def low_priority_task(func, args=None, kwargs=None, task_id=None, producer=None, link=None, link_error=None, **options):
    func.apply_async(args=args, kwargs=kwargs, task_id=task_id, producer=producer, link=link, link_error=link_error,
                     queue='low_priority', **options)



# # 数据处理任务
# def async_data_preprocess_task(json_file, task_id):
#     """
#     样本数据处理任务，包括检测结果处理和分类结果处理
#     :param json_file: 确认后的检测结果
#     :task_id: 任务id
#     """
#     task_dao = TaskDao()
#     task = task_dao.find_one({'id': task_id})
#     # task.code = async_data_preprocess_task.request.id
#     task.status = 'STARTED'
#     task_dao.save(task)
#
#     data = json.loads(json_file)
#     key_list = data.keys()
#     for img_name in key_list:  #['task_info', '图片名1', '图片名2', ..., '图片名n']
#         if img_name == 'task_info':
#             continue
#         sample_info_dict = {}     # 存放样本信息表
#         image_info = data[img_name]["image_info"]
#         object_infos = data[img_name]["object_infos"]
#         filename = get_path_name_ext(image_info["path"])
#
#         # 根据卫星型号读取对应参数文件
#         sat_type = image_info['sat_type']
#         sample_config_path = SAMPLE_CONFIG_MAP[sat_type]
#         sample_config = json.load(sample_config_path)
#         # 修改config的参数，下面两个参数对于检测结果数据样本处理和分类结果样本处理通用
#         sample_config['common_params']['src_image_path'] = image_info['path']   #####可能还需要修改，这里为图片目录
#
#         # 考虑样本处理的结果为唯一路径
#         # 输出为SAMPLE_INFO_SAVE_PATH/task_id/imagename/..
#         # 此处为先将检测结果的dict转换成对应的txt标注文件
#         sample_save_dir = os.path.join(SAMPLE_INFO_SAVE_PATH, str(task_id), filename)
#         annotation_txt_dir = os.path.join(sample_save_dir, 'annotation_txt')
#         make_dir(annotation_txt_dir)
#         parse_dict_to_annotation_txt(object_infos, annotation_txt_dir)
#         sample_config['common_params']['src_txt_path'] = annotation_txt_dir
#
#         task_names = ['detection', 'classification']
#         for task_name in task_names:
#             # 样本结果输出路径SAMPLE_INFO_SAVE_PATH/task_id/imagename/(detection/classification)
#             dst_dir = os.path.join(sample_save_dir, task_name)
#             make_dir(dst_dir)
#             sample_config['common_params']['dst_dir'] = dst_dir
#
#             if task_name == 'detection':
#                 # 针对检测结果数据样本处理，修改sample_config
#                 sample_config['steps'] = ['CenterCut','NegCut','Resize','Rotate','FogAugment']
#                 detection_preprocess_api(sample_config, task)
#
#             if task_name == 'classification':
#                 sample_config['steps'] = ['FineGrainedCrop']
#                 classification_preprocess_api(sample_config, task)
#
#         # 删除临时生成的标注txt
#         os.remove(annotation_txt_dir)
#
#         detection_txt_path = os.path.join(sample_save_dir, 'detection', 'allAugData','txt')
#         detection_image_number = len(os.listdir(detection_txt_path))
#         detection_object_number = get_object_number_by_txts(detection_txt_path)
#
#         classification_txt_path = os.path.join(sample_save_dir, 'classification', 'allAugData','txt')
#         classification_image_number = len(os.listdir(classification_txt_path))
#         classification_object_number = get_object_number_by_txts(classification_txt_path)
#
#         current_data_preprocess_task = task_dao.find_one(dict(id=task_id))
#         sample_info_dict['path'] = sample_save_dir
#         sample_info_dict['detection_image_number'] = detection_image_number
#         sample_info_dict['detection_object_number'] = detection_object_number
#         sample_info_dict['classification_image_number'] = classification_image_number
#         sample_info_dict['classification_object_number'] = classification_object_number
#         sample_info_dict['is_balance'] = False
#         sample_info_dict['task'] = current_data_preprocess_task
#
#         sample_info_dict['image'] = image_dao.find_one(dict(filename=image_info['filename']))
#         sample_info_dict['is_deleted'] = 0
#         sample_info = sample_info_dao.create(sample_info_dict)
#         # 存入样本库中
#         sample_info_dao.save(sample_info)
#         print(image_info['path'], "样本数据处理结束,且已存入样本库中！")


# ---------------------测试多进程的代码----------------------------------------
# ------------------------below---------------------------------------------

# from mmdet.apis import init_detector, inference_detector, show_result# , draw_poly_detections
# from mmcv import Config
#
# def get_label_class_from_txt(txt_path, add_others=True):
#     with open(txt_path, 'r') as txt:
#         lines = txt.readlines()
#         label_class = []
#         for line in lines:
#             line = line.strip()
#             label_class.append(line)
#         if add_others:
#             label_class.append('others')
#         return tuple(label_class)
#
# def load_cfg(cfg_path, add_others=False):
#     if isinstance(cfg_path, Config):
#         cfg = cfg_path
#         model_type = cfg.model['type']
#     else:
#         # 从json路径种加载config，并调整相应变量
#         cfg = Config.fromfile(cfg_path)
#         model_type = cfg.model['type']
#         # 转换部分参数中的tuple
#         cfg.model['backbone']['out_indices'] = tuple(cfg.model['backbone']['out_indices'])
#         cfg.data['train']['img_scale'] = tuple(cfg.data['train']['img_scale'])
#         cfg.data['test']['img_scale'] = tuple(cfg.data['test']['img_scale'])
#         cfg.workflow = [tuple(flow) for flow in cfg.workflow]
#
#     # 这里设计为config里保存类别txt的路径，然后这里直接读取得到类别数量和种类
#     label_class_txt_path = cfg.data['label_class_txt_path']
#     if label_class_txt_path is not None:
#         if model_type == 'CascadeRCNN':
#             # cascade里有三个bbox_head
#             label_classes = get_label_class_from_txt(label_class_txt_path, add_others=add_others)
#             num_classes = len(label_classes) + 1 # 包括background
#             for head in cfg.model['bbox_head']:
#                 head['num_classes'] = num_classes
#         elif model_type == 'RoITransformer':
#             # roi-transformer里有bbox和rbbox
#             label_classes = get_label_class_from_txt(label_class_txt_path, add_others=add_others)
#             num_classes = len(label_classes) + 1 # 包括background
#             cfg.model['bbox_head']['num_classes'] = num_classes
#             cfg.model['rbbox_head']['num_classes'] = num_classes
#     else:
#         if add_others:
#             label_classes = tuple(['bigship', 'others'])
#             num_classes = 3
#             if model_type == 'CascadeRCNN':
#                 for head in cfg.model['bbox_head']:
#                     head['num_classes'] = num_classes
#             elif model_type == 'RoITransformer':
#                 cfg.model['bbox_head']['num_classes'] = num_classes
#                 cfg.model['rbbox_head']['num_classes'] = num_classes
#         else:
#             label_classes = tuple(['bigship'])
#             num_classes = 2
#             if model_type == 'CascadeRCNN':
#                 for head in cfg.model['bbox_head']:
#                     head['num_classes'] = num_classes
#             elif model_type == 'RoITransformer':
#                 cfg.model['bbox_head']['num_classes'] = num_classes
#                 cfg.model['rbbox_head']['num_classes'] = num_classes
#     return cfg, label_classes
#
#
# import threading
# from multiprocessing import Process
# from torch.cuda import empty_cache, memory_allocated, memory_cached, set_device, current_device
# class MyThread(Process):
#     def __init__(self, gpu):
#         # threading.Thread.__init__(self)
#         super().__init__()
#         self.gpu = gpu
#         current_process()._config = {'semprefix': '/mp'}
#         self.config_file = '/share/jgh/share_nfs/my_config/tianzhin3/ship/RoITransformer.py'
#         self.checkpoint_file = '/share/jgh/share_nfs/work_dirs/tianzhiv3/ship/RoI_0605_train_anchor24_batch2_lr001_Res50/latest.pth'
#         self.cfg, self.classnames = load_cfg(self.config_file)
#         os.environ["CUDA_VISIBLE_DEVICES"] = self.gpu
#         self.result = []
#         self.sign = None
#
#
#
#     def run(self):
#         print("rurururururu")
#         print("cuda:{}".format(self.gpu))
#
#         model = init_detector(self.cfg, self.checkpoint_file, device='cuda:0')
#         for i in range(4):
#             result = inference_detector(model, np.zeros((1024, 1024, 3)))
#             time.sleep(10)
#             print("{} is runing".format(self.gpu))
#
#         self.result = result
#         self.sign = "222222"
#         del model
#
#
#     def get_result(self):
#         print("-" * 50)
#         print(self.result)
#         print(self.sign)


# ---------------------测试多进程的代码----------------------------------------
# ------------------------upper---------------------------------------------


# ps -ef | grep celery | grep -v grep | awk '{print $2}' | xargs kill -9
@task(bind=True, base=CallbackTask, autoretry_for=(Exception,))
def celery_add(self, a, b):
    print("------------------")
    print(a + b)

    current_process()._config = {'semprefix': '/mp'}

    threads = []
    for i in range(2):
        myThread = MyThread('0')
        myThread.start()
        threads.append(myThread)

    for i in range(2):
        myThread = MyThread('1')
        myThread.start()
        threads.append(myThread)

    for thread in threads:
        thread.join()

    for thread in threads:
        thread.get_result()


    print("z" * 50)




# 这里用自定义的回调函数做装饰器，任务结束会执行CallbackTask里的内容
@task(bind=True, base=CallbackTask, autoretry_for=(Exception,))
# 核心代码：目标检测识别异步任务
def async_inference_new_task(self, data, task_id):
    from .config import SAT_CONFIG_MAP, AVAILABLE_GPU_THRESH, INFER_BASE_DIR, CHECK_AVAILABLE_GPU_THRESH
    # 待检测图片信息
    image_info = data['image_info']
    # 当前图片是第几张图
    cur_index = data['cur_index']
    # 总图片数量
    all_image_nums = data['all_image_nums']

    # 想要在celery中使用多进程需要打开这个
    # mult_process
    current_process()._config = {'semprefix': '/mp'}
    # mp.set_start_method('fork')


    # 找到对应任务
    task_dao = TaskDao()
    task = task_dao.find_one(dict(id=task_id))
    if task.status == "FAILURE":
        task.status = "PENDING"
    devices = []
    while True:
        # 判断可用的GPU设备
        devices = get_available_gpu_devices(AVAILABLE_GPU_THRESH)
        if len(devices) > 0:
            break
        else:
            print('当前GPU资源不足，任务等待中')
            task = task_dao.find_one(dict(id=task_id))
            task.info = '当前GPU资源不足，任务等待中'
            task_dao.save(task)
            time.sleep(1)


    # 将celery的code保存进task中，为了以后能够获取到结果
    # 获取任务code
    task = task_dao.find_one(dict(id=task_id))
    task.code = async_inference_new_task.request.id
    # task.status = 'STARTED'
    task_dao.save(task)

    
    result = {}
    # _image_index = 0
    error_info = ''

    # 获得对应检测网络config文件等
    # sat_type = image_info['sat_type']
    sat_type="WORLDVIEW"
    print(sat_type,"-------")
    detection_config, _ = cfgs_utils.load_cfg(SAT_CONFIG_MAP[sat_type]['detection']['config_path'])
    detection_ckpt_path = SAT_CONFIG_MAP[sat_type]['detection']['checkpoint_path']
    detection_class_txt_path = SAT_CONFIG_MAP[sat_type]['detection']['class_txt_path']

    # 初始化分类模型
    classifier = None

    try:
        # 每个GPU上再开的进程数量，比如有M个GPU，那么总的进程数量就是 M * group_gpu_threads_nums
        group_gpu_threads_nums = 2
        # 初始化检测网络
        detector = DetectorModel(config_file=detection_config,
                                 image_info_list=[image_info],
                                 checkpoint_path=detection_ckpt_path,
                                 label_class_txt_path=detection_class_txt_path,
                                 task=task,
                                 use_tqdm=True,
                                 devices=devices,
                                 group_gpu_threads_nums=group_gpu_threads_nums)

        # while(True):
        #     if check_available_gpu_devices(devices, check_available_threshold=CHECK_AVAILABLE_GPU_THRESH) == True:
        #         break
        #     else:
        #         print("初始化模型后内存暂时还不足以支撑预测")
        #         task = task_dao.find_one(dict(id=task_id))
        #         task.info = '初始化模型后，当前GPU资源不足，任务等待中'
        #         task_dao.save(task)
        #         time.sleep(1)


        # 判断是否SAR图像，如果是SAR图像还需要对其进行亮度进行处理，传入一个[min_value，max_value]
        if 'SAR' in image_info['sensor_type']:
            convert_dataype = DatatypeConvert()
            sar_quan = convert_dataype.get_sar_quantitative(image_info['path'])
        else:
            sar_quan = None

        task.status = 'STARTED'
        task_dao.save(task)

        # 检测结果切片保存路径
        dst_folder = pathlib.Path(INFER_BASE_DIR).joinpath(str(task.task_user_id), str(task.id))
        dst_folder.mkdir(parents=True, exist_ok=True)

        # 进行检测任务
        detection_infos = detector.inference_work(image_info=image_info,
                                                image_index=cur_index,
                                                total_image_nums=all_image_nums,
                                                  dst_folder=dst_folder,
                                                  sar_quan=sar_quan)


        if 'classification' in SAT_CONFIG_MAP[sat_type]:
            cls_config_path = SAT_CONFIG_MAP[sat_type]['classification']['config_path']
            cls_ckpt_path = SAT_CONFIG_MAP[sat_type]['classification']['checkpoint_path']
            cls_class_txt_path = SAT_CONFIG_MAP[sat_type]['classification']['class_txt_path']
            classifier = InferClassModel(config=cls_config_path,
                                         checkpoint_path=cls_ckpt_path,
                                         class_txt_path=cls_class_txt_path,
                                         task=task,
                                         gpu=devices[0])
            classifier.init_network()


        task.status = 'STARTED'
        task_dao.save(task)

        json_path = "/home/software_storage/mltds-new/backend/mltds/json/{}.json".format(image_info['filename'])
        if os.path.exists(json_path):
            with open(json_path, 'r') as f_r:
                detection_infos = json.load(f_r)
        else:
            if classifier is not None:
                detection_infos = classifier.inference_work(detection_infos=detection_infos)
                detection_infos = history_activity_info_dao.get_predict_ship_number(input_infos=detection_infos)



        # TODO:后处理
        result[image_info['filename']] = detection_infos
        # TODO:输出检测结果xml

    except Exception as e:
        error_info = error_info + '|处理图像【{}】时出错：{}|'.format(image_info['filename'], e)
        print(error_info)
        traceback.print_exc()
        task.info = "处理图像时发生错误!!:{}".format(e)
        task.status = "FAILURE"
        task.update_time = datetime.now()
        task_dao.save(task)
        # if detector is not None:
        #     detector.destroy_networks()

        if classifier is not None:
            classifier.destroy_network()
        # 当发生错误后重试的次数
        raise self.retry(exc=e, countdown=10)


    # 成功时执行
    else:
        task.info = "检测识别完成({}/{})".format(cur_index + 1, all_image_nums)
        task.status = 'SUCCESS'
        task.progress = 100
        task.update_time = datetime.now()
        task_dao.save(task)

        
        
    # 释放网络资源
    # detector.destroy_networks()
    # if classifier is not None:
    #     classifier.destroy_network()
    
    # 输出结果xml文件
    # output_detection_result_xml(detection_result=result)
    output_detection_result_txt(result)
    output_detection_result_txt_only_relation(result)
    # 这里return会将结果暂存至celery设置backend（目前设置的是rabbitmq）中
    # 可以通过task的code取出结果，结果必须满足json形式
    return json.dumps(result, cls=JsonToDatetime)


# # 这里用自定义的回调函数做装饰器，任务结束会执行CallbackTask里的内容
# @task(base=CallbackTask)
# # 核心代码：目标检测识别异步任务
# def async_inference_new_task(data, task_id):
#     from .config import SAT_CONFIG_MAP, AVAILABLE_GPU_THRESH, INFER_BASE_DIR
#     # 图像信息列表image_info_lsit : [{'filename': 'xxx.tif', 'sat_type': 'GF2', ...}]
#     image_info = data['image_info']
#     cur_index = data['cur_index']
#     all_image_nums = data['all_image_nums']
#
#     # 找到对应任务
#     task_dao = TaskDao()
#     task = task_dao.find_one(dict(id=task_id))
#     devices = []
#     while True:
#         # 判断可用的GPU设备
#         devices = get_available_gpu_devices(AVAILABLE_GPU_THRESH)
#         if len(devices) > 0:
#             break
#         else:
#             print('当前GPU资源不足，任务等待中')
#             task.info = '当前GPU资源不足，任务等待中'
#             task_dao.save(task)
#             time.sleep(1)
#
#     # 获取任务code
#     task.code = async_inference_new_task.request.id
#     # task.status = 'STARTED'
#     task_dao.save(task)
#     # 按卫星型号进行分组 {'GF2':[], 'GF3':[]}
#
#     sat_image_info_dict = dict()
#     for image_info in image_info_list:
#         sat_type = image_info['sat_type']
#         if sat_type not in sat_image_info_dict:
#             sat_image_info_dict[sat_type] = []
#         sat_image_info_dict[sat_type].append(image_info)
#
#     result = {}
#     _image_index = 0
#     error_info = ''
#     # 按卫星型号分别进行检测识别
#     for sat_type in sat_image_info_dict.keys():
#         _image_info_list = sat_image_info_dict[sat_type]
#         sat_type = image_info['sat_type']
#         # 获得对应检测网络config文件等
#         detection_config, _ = cfgs_utils.load_cfg(SAT_CONFIG_MAP[sat_type]['detection']['config_path'])
#         detection_ckpt_path = SAT_CONFIG_MAP[sat_type]['detection']['checkpoint_path']
#         detection_class_txt_path = SAT_CONFIG_MAP[sat_type]['detection']['class_txt_path']
#         detector = DetectorModel(config_file=detection_config,
#                                  image_info_list=_image_info_list,
#                                  checkpoint_path=detection_ckpt_path,
#                                  label_class_txt_path=detection_class_txt_path,
#                                  task=task,
#                                  use_tqdm=True,
#                                  devices=devices)
#         # 初始化检测网络
#         detector.init_networks()
#         # 设置分类网络参数
#         classifier = None
#         if 'classification' in SAT_CONFIG_MAP[sat_type]:
#             cls_config_path = SAT_CONFIG_MAP[sat_type]['classification']['config_path']
#             cls_ckpt_path = SAT_CONFIG_MAP[sat_type]['classification']['checkpoint_path']
#             cls_class_txt_path = SAT_CONFIG_MAP[sat_type]['classification']['class_txt_path']
#             classifier = InferClassModel(config=cls_config_path,
#                                          checkpoint_path=cls_ckpt_path,
#                                          class_txt_path=cls_class_txt_path,
#                                          task=task,
#                                          gpu=devices[0])
#             classifier.init_network()
#
#         # 循环遍历输入图像，对每张图进行检测识别
#         for _image_info in _image_info_list:
#             try:
#                 sub_task = task_dao.create(dict(
#                     identifier="{}_{}->({}/{})".format(task.identifier[5:], _image_info['filename'], _image_index + 1,
#                                                        len(_image_info_list)),
#                     name=task.name,
#                     category=task.category,
#                     task_user=task.task_user,
#                     code=async_inference_new_task.request.id))
#                 task_dao.save(sub_task)
#
#                 dst_folder = pathlib.Path(INFER_BASE_DIR).joinpath(str(task.task_user.id), str(sub_task.id))
#                 dst_folder.mkdir(parents=True, exist_ok=True)
#
#                 detection_infos = detector.inference_work(image_info=_image_info,
#                                                           image_index=_image_index,
#                                                           total_image_nums=len(image_info_list),
#                                                           dst_folder=dst_folder,
#                                                           sub_task_id=sub_task.id)
#                 if classifier is not None:
#                     detection_infos = classifier.inference_work(detection_infos=detection_infos)
#                     detection_infos = history_activity_info_dao.get_predict_ship_number(input_infos=detection_infos)
#                 # TODO:后处理
#                 result[_image_info['filename']] = detection_infos
#                 # TODO:输出检测结果xml
#
#             except Exception as e:
#                 error_info = error_info + '|处理图像【{}】时出错：{}|'.format(_image_info['filename'], e)
#                 print(error_info)
#                 sub_task.info = "处理图像时发生错误:{}".format(e)
#                 sub_task.status = "FAILURE"
#                 sub_task.update_time = datetime.now()
#                 task_dao.save(sub_task)
#             # 成功时执行
#             else:
#                 sub_task.info = "检测识别完成({}/{})".format(_image_index + 1, len(_image_info_list))
#                 sub_task.status = 'SUCCESS'
#                 sub_task.progress = 100
#                 sub_task.update_time = datetime.now()
#                 task_dao.save(sub_task)
#
#             _image_index += 1
#
#         # 释放网络资源
#         detector.destroy_networks()
#         if classifier is not None:
#             classifier.destroy_network()
#
#     task.progress = 100
#     # TODO:info可以补充更多内容如（数量等等）
#     task.info = '检测识别完成' if error_info is None else '检测识别完成({})'.format(error_info)
#     task_dao.save(task)
#
#     # 输出结果xml文件
#     # output_detection_result_xml(detection_result=result)
#
#     # 这里return会将结果暂存至celery设置backend（目前设置的是rabbitmq）中
#     # 可以通过task的code取出结果，结果必须满足json形式
#     return json.dumps(result, cls=JsonToDatetime)

# 工具函数------------------------------
class JsonToDatetime(json.JSONEncoder):
    """
    JSONEncoder不知道怎么去把这个数据转换成json字符串的时候，
    它就会调用default()函数，default()函数默认会抛出异常。
    所以，重写default()函数来处理datetime类型的数据。

    """

    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.strftime('%Y-%m-%d %H:%M:%S')
        else:
            return json.JSONEncoder.default(self, obj)

# 样本数据处理需要用到的工具函数
def parse_dict_to_annotation_txt(object_infos, annotation_path):
    """
    将检测结果dict中的目标信息提取出来，并生成annotation txt文件，存至本地
    :param object_infos: 检测结果的目标信息,形如{{},{},...,{}}
    :param annotation_path: 生成目标信息标注txt的存放路径
    """
    with open(annotation_path, "w") as fw:
        for obj in object_infos:
            print(obj)
            fw.write(obj["classname"] + "," + obj["typename"] + " " + 
                    str(obj["bbox"][0]) + " " + str(obj["bbox"][1]) + " " + 
                    str(obj["bbox"][2]) + " " + str(obj["bbox"][3]) + " " + 
                    str(obj["bbox"][4]) + " " + str(obj["bbox"][5]) + " " + 
                    str(obj["bbox"][6]) + " " + str(obj["bbox"][7]) + "\n")
    fw.close()
def get_file_name(img_path):
    """
    根据img_path,返回其对应的目录名，文件名，后缀名
    :param img_path:图像路径
    :return : root_path, file_name, ext
    """
    (root_path, name) = os.path.split(img_path)
    (file_name, ext) = os.path.splitext(name)
    return root_path, file_name, ext
    
def get_resolution(tiff_path):
    """
    获取图像的分辨率
    :param tiff_path: tiff图路径
    :return resolution: 图像的分辨率
    """
    dataset = gdal.Open(tiff_path)
    geo = dataset.GetGeoTransform()
    resolution = geo[1]
    return resolution

def get_object_number_by_txts(txts_path):
    """
    统计图片处理(detection or classification)结果后的目标数目
    :param txts_path: 所有txt所在的根目录
    :return: 目标数目
    """
    txt_names = os.listdir(txts_path)
    object_count = 0
    for txt_name in txt_names:
        txt_path = os.path.join(txts_path, txt_name)
        with open(txt_path, 'r') as fi:
            object_count += len(fi.readlines())
    return object_count

# 获取当前可用gpu设备情况
def get_available_gpu_devices(available_threshold=0.5):
    # 初始化
    pynvml.nvmlInit()
    device_num = pynvml.nvmlDeviceGetCount()
    available_devices= []
    for i in range(device_num):
        handle = pynvml.nvmlDeviceGetHandleByIndex(i)
        memory_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
        name = str(pynvml.nvmlDeviceGetName(handle))
        total = int(memory_info.total)
        free = int(memory_info.free)
        used = int(memory_info.used)
        # 空闲使用率超过阈值则视为可用
        if free / total >= available_threshold:
            available_devices.append(i)
            print('available device:', i)
    pynvml.nvmlShutdown()
    return available_devices

def check_available_gpu_devices(devices, check_available_threshold=0.4):
    pynvml.nvmlInit()
    flag = True
    for device_id in devices:
        handle = pynvml.nvmlDeviceGetHandleByIndex(device_id)
        memory_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
        total = int(memory_info.total)
        free = int(memory_info.free)
        if free / total < check_available_threshold:
            flag = False
            break
    pynvml.nvmlShutdown()
    return flag

def output_detection_result_txt(detection_result):
    print(detection_result)
    DEFAULT_CONFIG_TRAINING_PATH = "./main_configs.json"
    f = open(DEFAULT_CONFIG_TRAINING_PATH, encoding='utf-8')
    config = json.load(f)
    infer_save_txt_path = config['COMMON']['INFER_SAVE_TXT']
    # print('ok' * 50)
    if not os.path.exists(infer_save_txt_path):
        os.makedirs(infer_save_txt_path)
    print('检测结果保存地址：{}'.format(infer_save_txt_path))
    for image_name in detection_result:
        image_result = detection_result[image_name]
        object_infos = detection_result[image_name]['object_infos']
        with open(os.path.join(infer_save_txt_path, image_name + '.txt'), 'w') as f_w:
            for object_info in object_infos:
                line_box = object_info['bbox']
                line_box = [str(int(b)) for b in line_box]
                line_box.insert(0, str(object_info['confidence']))
                line_box.insert(0, object_info['classname'] + ',' + object_info['typename'])
                info = ' '.join(line_box)
                f_w.write(info.strip() + '\n')


def output_detection_result_txt_only_relation(detection_result):
    print(detection_result)
    DEFAULT_CONFIG_TRAINING_PATH = "./main_configs.json"
    f = open(DEFAULT_CONFIG_TRAINING_PATH, encoding='utf-8')
    config = json.load(f)
    infer_save_txt_path = config['COMMON']['RELATION_TXT']
    if not os.path.exists(infer_save_txt_path):
        os.makedirs(infer_save_txt_path)

    # print('ok' * 50)
    print('检测结果保存地址：{}'.format(infer_save_txt_path))
    for image_name in detection_result:
        image_result = detection_result[image_name]
        object_infos = detection_result[image_name]['object_infos']
        with open(os.path.join(infer_save_txt_path, image_name + '.txt'), 'w') as f_w:
            for object_info in object_infos:
                if 'ship_number' not in object_info.keys() or object_info['ship_number'] == '':
                    continue
                line_box = object_info['bbox']
                line_box = [str(int(b)) for b in line_box]
                line_box.insert(0, str(object_info['confidence']))
                line_box.insert(0, object_info['classname'] + ',' + object_info['typename'] + ',' + object_info['ship_number'])
                info = ' '.join(line_box)
                f_w.write(info.strip() + '\n')


# 输出检测结果xml
def output_detection_result_xml(detection_result):
    # TODO:待修改，先不按规定格式写
    for image_name in detection_result:
        image_result = detection_result[image_name]
        image_path = image_result['image_info']['path']
        output_xml_path = pathlib.Path(image_path).with_suffix('.xml')
        # print('xmlpath:', output_xml_path)
        # with open('/home/yiyonghao/tmp/tmp.txt', "w") as fw:
        #     fw.write('\n'+ str(image_result))
        with open(output_xml_path, 'a') as fw:
            xmltodict.unparse(input_dict=image_result,  pretty=True)



