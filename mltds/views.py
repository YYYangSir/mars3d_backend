from django.http import JsonResponse
import json
import os
import datetime
from lxml import etree
import traceback
from .utils import make_response_dict
from django.views.decorators.csrf import csrf_exempt
from PIL import Image, ImageEnhance
import logging
logger = logging.getLogger(__name__)
# 根据服务端请求判断是否进行图像数据类型转换
@csrf_exempt
# def judge(request):
#     if request.method == 'POST':
#         print("---------------------------------------------------------------")
#         # 判定路径文件是否存在
#         res = make_response_dict(result=dict(message='未完成样本数据处理', status='FAILED'))
#         return JsonResponse(res)
        
@csrf_exempt
def judge(request):
    logger.info("Request received")  # 查看日志是否输出
    # 模拟耗时操作
    import time
    time.sleep(1)
    res = {
        "result": {
            "message": "新增数据成功"
        },
        "status": "success"
    }
    return JsonResponse(res)
