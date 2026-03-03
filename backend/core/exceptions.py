from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
import logging

logger = logging.getLogger(__name__)

def custom_exception_handler(exc, context):
    # 1. 先调用 DRF 默认的异常处理函数，获取标准的 response
    response = exception_handler(exc, context)

    if response is not None:
        # 2. 如果是 DRF 能识别的异常（如 400校验错误, 401未登录, 403越权等）
        error_msg = '请求出错'
        
        # 尝试从复杂的默认报错字典中，提取出第一条最直观的错误信息
        if isinstance(response.data, dict):
            # 获取字典的第一个键值对，例如 'tags': ['Expected a list...']
            first_key = list(response.data.keys())[0]
            first_error = response.data[first_key]
            
            # 如果是列表，取第一项；否则直接转字符串
            if isinstance(first_error, list):
                error_msg = f"{first_key} 字段错误: {first_error[0]}"
            else:
                error_msg = str(first_error)
        elif isinstance(response.data, list):
            error_msg = str(response.data[0])
            
        # 统一覆写返回的数据格式
        response.data = {
            'error': error_msg,
            'details': response.data # 保留原始报错细节供开发者排查
        }
    else:
        # 3. 发生了未被捕获的致命异常（也就是传说中的 500 服务器崩溃）
        logger.error(f"服务器致命错误: {exc}")
        
        # 拦截掉 Django 默认的恐怖 HTML 报错页，返回优雅的 JSON
        response = Response({
            'error': '服务器内部开小差了，请稍后再试或联系管理员',
            'details': str(exc) # 开发阶段可以保留，正式上线后建议设为 "请查看服务器日志"
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return response