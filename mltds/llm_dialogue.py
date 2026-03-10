"""
与llm-dialogue.py内容相同的模块，提供标准导入格式
"""
from importlib.util import spec_from_file_location, module_from_spec
import os
import sys

# 动态导入llm-dialogue.py
module_name = "llm_dialogue_impl"
file_path = os.path.join(os.path.dirname(__file__), "llm-dialogue.py")
spec = spec_from_file_location(module_name, file_path)
module = module_from_spec(spec)
sys.modules[module_name] = module
spec.loader.exec_module(module)

# 导出需要的函数
load_model = module.load_model
generate_response = module.generate_response

# 导出其他类
KnowledgeBase = module.KnowledgeBase
QA_System = module.QA_System
RAG_Engine = module.RAG_Engine
