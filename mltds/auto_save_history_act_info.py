from watchdog.observers import Observer
from watchdog.events import *
from watchdog.utils.dirsnapshot import DirectorySnapshot, DirectorySnapshotDiff

from .dao import ImageInfoDao, TaskDao, UserDao, HistoryActivityInfoDao
from .tasks import async_inference_new_task
from .config import AUTO_DETECTION_TASK_PATH, IMAGE_FORMAT, INFER_BASE_DIR, INFER_BASE_DIR
from .code.viewer.GetImageInfo import TiffDataset
from .code.viewer.GetImageInfo import TiffDataset
import threading
import time
import pathlib
import xmltodict
import gdal
import time
from .auto_detection import FileEventHandler

class HisActInfoFileEvent(FileEventHandler):

    def __init__(self, aim_path, snap_time=0.2, file_format='.json'):
        super().__init__(aim_path, snap_time, file_format)

    def checkSnapshot(self):
        snapshot = DirectorySnapshot(self.aim_path)
        diff = DirectorySnapshotDiff(self.snapshot, snapshot)
        self.snapshot = snapshot
        self.timer = None
        
        print("监测到文件更新:", diff.files_created)        
        # 若存在文件改变
        if len(diff.files_created) >= 0:
            for json_path in diff.files_created:
                haidao = HistoryActivityInfoDao()
                haidao.save_his_act_info(json_path)

class HisDirMonitor(object):
    """文件夹监视类"""
    
    def __init__(self, aim_path):
        """构造函数"""
        
        self.aim_path= aim_path
        self.observer = Observer()
    
    def start(self):
        """启动"""
        
        event_handler = HisActInfoFileEvent(self.aim_path)
        self.observer.schedule(event_handler, self.aim_path, True)
        self.observer.start()
    
    def stop(self):
        """停止"""
        
        self.observer.stop()