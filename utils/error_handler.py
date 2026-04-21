import logging
import sys
import traceback
from datetime import datetime
from flask import jsonify, current_app
from functools import wraps

def setup_logger(name='train_system', level=logging.DEBUG):
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    if not logger.handlers:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(module)s:%(lineno)d - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        console_handler.setFormatter(formatter)
        
        logger.addHandler(console_handler)
    
    return logger

logger = setup_logger()

class APIError(Exception):
    def __init__(self, message, status_code=400, error_code=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
    
    def to_dict(self):
        result = {
            'success': False,
            'message': self.message
        }
        if self.error_code:
            result['error_code'] = self.error_code
        return result

def log_exception(e, context=""):
    error_msg = f"{type(e).__name__}: {str(e)}"
    if context:
        error_msg = f"[{context}] {error_msg}"
    
    tb_str = traceback.format_exc()
    logger.error(f"{error_msg}\n{tb_str}")

def api_error_response(message, status_code=500, error_code=None):
    response = {
        'success': False,
        'message': message
    }
    if error_code:
        response['error_code'] = error_code
    
    return jsonify(response), status_code

def handle_db_error(e, context="数据库操作"):
    log_exception(e, context)
    
    error_msg = str(e).lower()
    
    if 'unique constraint' in error_msg or 'duplicate' in error_msg:
        return api_error_response(f'{context}失败：数据已存在', 400, 'DUPLICATE_ERROR')
    elif 'foreign key' in error_msg:
        return api_error_response(f'{context}失败：关联数据不存在', 400, 'FOREIGN_KEY_ERROR')
    elif 'operationalerror' in error_msg or 'connection' in error_msg:
        return api_error_response(f'{context}失败：数据库连接错误', 503, 'DB_CONNECTION_ERROR')
    elif 'integrityerror' in error_msg:
        return api_error_response(f'{context}失败：数据完整性错误', 400, 'INTEGRITY_ERROR')
    else:
        if current_app and current_app.debug:
            return api_error_response(f'{context}失败：{str(e)}', 500, 'DB_ERROR')
        return api_error_response(f'{context}失败，请稍后重试', 500, 'DB_ERROR')

def handle_api_route(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except APIError as e:
            log_exception(e, "API错误")
            return jsonify(e.to_dict()), e.status_code
        except ValueError as e:
            log_exception(e, "参数值错误")
            return api_error_response(f'参数错误：{str(e)}', 400, 'VALUE_ERROR')
        except TypeError as e:
            log_exception(e, "类型错误")
            return api_error_response(f'数据类型错误', 400, 'TYPE_ERROR')
        except KeyError as e:
            log_exception(e, "键错误")
            return api_error_response(f'缺少必要参数：{str(e)}', 400, 'KEY_ERROR')
        except Exception as e:
            from sqlalchemy.exc import SQLAlchemyError, IntegrityError, OperationalError
            
            if isinstance(e, (SQLAlchemyError, IntegrityError, OperationalError)):
                return handle_db_error(e, "数据库操作")
            
            log_exception(e, "未预期的错误")
            
            if current_app and current_app.debug:
                return api_error_response(f'系统错误：{type(e).__name__}: {str(e)}', 500, 'INTERNAL_ERROR')
            return api_error_response('系统内部错误，请稍后重试', 500, 'INTERNAL_ERROR')
    
    return decorated_function
