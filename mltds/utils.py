import os
import json

def get_path_name_ext(file_url, only_short_name=True):
    """
    获取文件路径， 文件名， 后缀名
    :param fileUrl:
    :return:
    """
    filepath, tmp_filename = os.path.split(file_url)
    shortname, extension = os.path.splitext(tmp_filename)
    if only_short_name:
        return shortname
    else:
        return filepath, shortname, extension

# 创建文件夹
def make_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)

# 生成标准格式的response,status表示状态,message中写提示消息
def make_response_dict(result=None, status='OK', message=''):
    # 这里统一一下状态
    # OK--成功, Forbidden--权限不足被拒绝, Error--报错, Expired--超时或用户过期
    if result is not None:
        res = dict(
            result=result,
            status=status,
            message=message,
        )
    else:
        res = dict(
            status=status,
            message=message,
        )
    return res

def load_main_params_from_json(json_path='main_configs.json', key_name=None):
    params = json.load(open(json_path, 'r'))
    if key_name is not None:
        return params[key_name]
    else:
        return params

# geoserver端口号解析函数，待改进
def get_geo_port(image_name):
    # 尚未完善image name 前两位不是数字的情况
    port = 8012
    try:
        ra_name = int(image_name[:2])
        if ra_name <= 13:
            port = 8013
        elif ra_name <= 19:
            port = 8014
    except:
        print('Image Name Wrong!')
    return port
