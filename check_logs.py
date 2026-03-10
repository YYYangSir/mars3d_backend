import os
import logging

logger = logging.getLogger('mltds')

def check_logs():
    """检查日志配置是否正常工作"""
    logger.debug('这是一条调试日志')
    logger.info('这是一条信息日志')
    logger.warning('这是一条警告日志')
    logger.error('这是一条错误日志')
    logger.critical('这是一条严重错误日志')
    
    log_path = '/home/sdc/yangziyan/mars3d-backend/backend/logs/django.log'
    if os.path.exists(log_path):
        print(f"日志文件已创建: {log_path}")
        print("最近的日志内容:")
        try:
            with open(log_path, 'r') as f:
                lines = f.readlines()
                for line in lines[-10:]:  # 显示最后10行
                    print(line.strip())
        except Exception as e:
            print(f"读取日志文件失败: {e}")
    else:
        print(f"警告：日志文件不存在: {log_path}")

if __name__ == '__main__':
    check_logs()
