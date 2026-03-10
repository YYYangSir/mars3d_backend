from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import json
import os
import time
import logging
import sys
import traceback
import requests

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='/home/sdc/yangziyan/mars3d-backend/logs/llm_dialogue.log',
    filemode='a'
)
logger = logging.getLogger(__name__)

# 直接从api.py导入generate_response函数
sys.path.append('/home/sdc/chenpengzhou/model_train_sys')
logger.info("尝试导入API函数...")

# 定义一个函数来直接调用generate_response而不使用importlib
def call_generate_response(messages):
    try:
        # 为避免continuous_chat被执行，我们直接读取api.py文件
        api_file_path = '/home/sdc/chenpengzhou/model_train_sys/api.py'
        with open(api_file_path, 'r') as file:
            api_code = file.read()
        
        # 提取generate_response函数的定义
        import re
        generate_response_code = re.search(r'def generate_response\(.*?\):.*?return response', api_code, re.DOTALL).group()
        
        # 创建本地命名空间
        local_namespace = {}
        
        # 执行requests和json的导入语句
        exec("import requests", globals(), local_namespace)
        exec("import json", globals(), local_namespace)
        
        # 执行generate_response函数定义
        exec(generate_response_code, globals(), local_namespace)
        
        # 调用函数
        result = local_namespace['generate_response'](messages)
        return result
    except Exception as e:
        logger.error(f"直接调用generate_response失败: {str(e)}\n{traceback.format_exc()}")
        return f"API调用失败: {str(e)}"

# 模型配置
MODELS_DIR = "/home/sdc/chenpengzhou/model_train_sys/models"
API_MODELS = {
    "DeepSeek-R1-Distill-Qwen-7b": {
        "name": "DeepSeek-R1-Distill-Qwen-7b",
        "description": "DeepSeek-R1-Distill 基于青云大模型的7B参数版本",
        "max_tokens": 4096,
        "temperature": 0.7
    }
}

# 尝试扫描模型目录，添加其他可能存在的模型
try:
    for folder in os.listdir(MODELS_DIR):
        folder_path = os.path.join(MODELS_DIR, folder)
        if os.path.isdir(folder_path) and folder not in API_MODELS:
            API_MODELS[folder] = {
                "name": folder,
                "description": f"本地模型 {folder}",
                "max_tokens": 4096,
                "temperature": 0.7
            }
except Exception as e:
    logger.error(f"扫描模型目录失败: {e}")

@csrf_exempt
@require_http_methods(["GET"])
def list_models(request):
    """获取可用模型列表"""
    try:
        model_list = []
        for model_id, config in API_MODELS.items():
            model_list.append({
                "id": model_id,
                "name": config.get("name", model_id),
                "description": config.get("description", "API模型"),
                "isLoaded": True  # API模式下假定所有模型都已加载
            })
        
        return JsonResponse({
            "status": "OK",
            "models": model_list
        })
    except Exception as e:
        logger.error(f"获取模型列表失败: {str(e)}\n{traceback.format_exc()}")
        return JsonResponse({
            "status": "Error",
            "message": f"获取模型列表失败: {str(e)}"
        }, status=500)

@csrf_exempt
@require_http_methods(["POST"])
def llm_dialogue(request):
    """处理大模型对话请求"""
    try:
        # 解析请求数据
        data = json.loads(request.body)
        user_message = data.get('message', '')
        model_id = data.get('model', 'DeepSeek-R1-Distill-Qwen-7b')
        
        # 记录详细的请求信息
        logger.info(f"收到对话请求: model={model_id}, message_length={len(user_message)}")
        
        # 检查请求参数
        if not user_message:
            logger.warning("收到空消息内容")
            return JsonResponse({"status": "Error", "message": "消息内容不能为空"}, status=400)
        
        # 检查模型是否存在
        if model_id not in API_MODELS:
            logger.warning(f"请求的模型不存在: {model_id}")
            return JsonResponse({
                "status": "Error", 
                "message": f"模型 {model_id} 不存在或未配置"
            }, status=400)
        
        start_time = time.time()
        
        # 准备调用API的消息格式
        messages = [{"role": "user", "content": user_message}]
        
        try:
            # 使用我们的直接调用函数
            logger.info("开始调用大模型API...")
            
            # 尝试直接向FastAPI发送请求，绕过api.py中间层
            url = "http://10.106.128.116:8000/generate"
            
            data = {
                "model": "ModelName",  # 根据API要求的模型名称
                "messages": messages,
                "temperature": 0.7,
                "max_tokens": 4000,
                "top_p": 1.0,
                "frequency_penalty": 0.0,
                "presence_penalty": 0.0,
                "stop": []
            }
            
            response_data = requests.post(url, json=data, timeout=60)
            
            # 检查响应
            if response_data.status_code == 200:
                result = response_data.json()
                # 从响应中获取生成的文本
                response_text = str(result['choices'][0]['message']['content']).strip()
                logger.info(f"API调用成功，响应长度: {len(response_text)}")
            else:
                logger.error(f"API请求失败，状态码: {response_data.status_code}")
                logger.error(f"API错误响应: {response_data.text}")
                raise Exception(f"API请求失败，状态码: {response_data.status_code}")
            
            # 检查响应是否为None或为空
            if not response_text:
                logger.error("API返回空响应")
                return JsonResponse({
                    "status": "Error",
                    "message": "大模型服务未返回有效响应",
                    "error_type": "null_response"
                }, status=502)
                
        except requests.exceptions.ConnectionError as e:
            logger.error(f"API连接错误: {str(e)}")
            return JsonResponse({
                "status": "Error",
                "message": "无法连接到大模型服务，请检查网络连接和服务状态",
                "error_type": "connection_error"
            }, status=503)
        except requests.exceptions.Timeout as e:
            logger.error(f"API请求超时: {str(e)}")
            return JsonResponse({
                "status": "Error",
                "message": "大模型服务响应超时，请稍后再试",
                "error_type": "timeout_error"
            }, status=504)
        except requests.RequestException as e:
            logger.error(f"API请求异常: {str(e)}")
            return JsonResponse({
                "status": "Error",
                "message": f"连接大模型服务失败: {str(e)}",
                "error_type": "request_error"
            }, status=503)
        except json.JSONDecodeError as e:
            logger.error(f"API响应JSON解析错误: {str(e)}")
            return JsonResponse({
                "status": "Error",
                "message": "大模型返回了无效的JSON格式",
                "error_type": "response_format_error"
            }, status=500)
        except Exception as e:
            logger.error(f"生成回复时出错: {str(e)}\n{traceback.format_exc()}")
            return JsonResponse({
                "status": "Error",
                "message": f"生成回复时出错: {str(e)}",
                "error_type": "generation_error"
            }, status=500)
        
        end_time = time.time()
        processing_time = end_time - start_time
        
        logger.info(f"请求处理完成，耗时: {processing_time:.2f}秒")
        
        return JsonResponse({
            "status": "OK", 
            "response": response_text,
            "model": model_id,
            "processing_time": f"{processing_time:.2f}秒"
        })
    
    except json.JSONDecodeError:
        logger.error("无效的请求JSON格式")
        return JsonResponse({
            "status": "Error", 
            "message": "无效的请求格式",
            "error_type": "invalid_request"
        }, status=400)
    except Exception as e:
        logger.error(f"处理对话请求时出错: {str(e)}\n{traceback.format_exc()}")
        return JsonResponse({
            "status": "Error", 
            "message": f"服务器处理错误: {str(e)}",
            "error_type": "server_error"
        }, status=500)

@csrf_exempt
@require_http_methods(["POST"])
def preload_model(request):
    """API模式下的模型预加载(实际上只返回成功，不进行加载)"""
    try:
        data = json.loads(request.body)
        model_id = data.get('model', 'DeepSeek-R1-Distill-Qwen-7b')
        
        if model_id not in API_MODELS:
            return JsonResponse({
                "status": "Error",
                "message": f"模型 {model_id} 不存在"
            }, status=400)
        
        # 记录预加载请求
        logger.info(f"收到模型预加载请求: {model_id}")
        
        return JsonResponse({
            "status": "OK",
            "message": f"模型 {model_id} 已准备就绪"
        })
    
    except Exception as e:
        logger.error(f"处理模型预加载请求失败: {str(e)}")
        return JsonResponse({
            "status": "Error",
            "message": f"处理请求失败: {str(e)}"
        }, status=500)
