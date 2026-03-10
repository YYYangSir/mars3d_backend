GEOSERVER_URL ="http://10.106.128.165:8012/geoserver/rest/" #"http://192.168.100.2:8012/geoserver/rest/"
GEOSERVER_WORKSPACE = 'cite'

ROOT_PATH = "/home/software_storage/mltds-new/backend/"





# 待修改
SAT_CONFIG_MAP = {
    'Google-1m': {
        'detection': {
            'config_path': ROOT_PATH + 'mltds/configs/sample/optical_detection.json',
            'checkpoint_path':ROOT_PATH+ 'mltds/configs/sample/epoch_12.pth', # '/home/software_storage/airs-detection/work_dirs/worldview_detection_1110/latest.pth',
            'class_txt_path': ROOT_PATH + 'mltds/configs/sample/detection-classes.txt',
        },
        'classification': {
            'config_path': ROOT_PATH + 'mltds/configs/classification_config/optical/less_1m/recognition_optical_1m_res152.json',
            'checkpoint_path': ROOT_PATH + 'mltds/configs/classification_checkpoint/optical/less_1m/model.ckpt',
            'class_txt_path': ROOT_PATH + 'mltds/configs/classification_config/optical/less_1m/classes_type.txt',
        }
    },

    'WORLDVIEW': {
            'detection': {
            'config_path': ROOT_PATH + 'mltds/configs/sample/optical_detection.json',
            'checkpoint_path':ROOT_PATH+ 'mltds/configs/sample/epoch_12.pth', #'/home/software_storage/airs-detection/work_dirs/worldview_detection_1110/latest.pth',
            'class_txt_path': ROOT_PATH + 'mltds/configs/sample/detection-classes.txt',
            },
            'classification': {
                'config_path': ROOT_PATH + 'mltds/configs/classification_config/optical/less_1m/recognition_optical_1m_5_9.json',
                'checkpoint_path': ROOT_PATH + 'mltds/configs/classification_checkpoint/optical/less_1m/only_5_9/model_6.ckpt',
                'class_txt_path': ROOT_PATH + 'mltds/configs/classification_config/optical/less_1m/classes_5_9.txt',
            }
        },
}

SAMPLE_CONFIG_MAP = {
    'Google-1m': '',
}

AVAILABLE_GPU_THRESH = 0.5
CHECK_AVAILABLE_GPU_THRESH = 0.3
# 图像类型-------------------------------------

IMAGE_FORMAT = ['.img', '.tiff', '.tif', '.png']
FILE_FORMAT = ['.tiff', '.tif', '.jpg', '.png', '.TIF']


# 路径设置------------------
AUTO_DETECTION_TASK_PATH = '/home/software_storage/mltds-new/backend/task_wachdog/task-xml'
AUTO_DETECTION_TASK_INPUT_MODE = 'xml'
# 查询默认路径下的config文件
DEFAULT_CONFIG_DIR = ROOT_PATH + 'mltds/configs/'
INFER_BASE_DIR = ROOT_PATH + 'mltds/static/mltds/detection'
THUMBNAIL_DIR = ROOT_PATH + 'mltds/static/mltds/thumbnail'
EXAMPLE_PATH = ROOT_PATH + 'mltds/static/mltds/target_examples/'

# 数据处理参数设置
SAMPLE_INFO_SAVE_PATH = '/share/rbh/dataset/nyy_dataset/images'

# 执行预测任务最小显存（MB）
MIN_INFER_GPU_MEMORY = 2000

# 数据库-----------
# 每页显示的条目个数
NUM_PER_PAGE = 20