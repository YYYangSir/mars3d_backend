'''
another testing tips:
dao.py and models.py use the relative path to import package
so execute the __main__.py to test, beyond the mltds and run shell "python -m mltds"
'''
import imp
import os

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.settings')
import django
django.setup()


# from .code.detection_and_classification.auto_train_code_in_code import AutoTrainModel
# auto_train_model = AutoTrainModel()
# auto_train_model.start()

from .auto_detection import DirMonitor
from .config import AUTO_DETECTION_TASK_PATH
import time
# ����xml����
monitor = DirMonitor(AUTO_DETECTION_TASK_PATH)
monitor.start()

try:
    while True:
        print('auto detection started ...')
        time.sleep(10)
except KeyboardInterrupt:
    monitor.stop()
    monitor.join()



# import xmltodict
# import pprint
# xml_path = '/home/kuanguang/mltds_final/mltds/backend/task-template.xml'
# with open(xml_path, encoding='utf-8') as fd:          # ��XML�ļ�װ�ص�dict����
#     doc = xmltodict.parse(fd.read())
#     pprint.pprint(doc)
#     print(doc['Params']['InputImages']['InputImage'])