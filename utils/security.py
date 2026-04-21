import re
import os
from datetime import datetime, date

def sanitize_string(value, max_length=255):
    if value is None:
        return ''
    value = str(value).strip()
    if max_length > 0:
        value = value[:max_length]
    return value

def validate_station_code(station_code):
    if not station_code:
        return False, '站点代码不能为空'
    pattern = r'^[A-Z]{2,5}$'
    if not re.match(pattern, station_code):
        return False, '站点代码必须为2-5个大写字母'
    return True, ''

def validate_station_name(station_name):
    if not station_name or not station_name.strip():
        return False, '站点名称不能为空'
    if len(station_name) > 50:
        return False, '站点名称不能超过50个字符'
    pattern = r'^[\u4e00-\u9fa5a-zA-Z0-9()（）\s·]+$'
    if not re.match(pattern, station_name):
        return False, '站点名称包含非法字符'
    return True, ''

def validate_train_number(train_number):
    if not train_number or not train_number.strip():
        return False, '车次号不能为空'
    train_number = train_number.strip()
    if len(train_number) > 20:
        return False, '车次号不能超过20个字符'
    pattern = r'^[A-Za-z0-9]+$'
    if not re.match(pattern, train_number):
        return False, '车次号只能包含字母和数字'
    return True, ''

def validate_train_type(train_type):
    valid_types = ['高铁', '动车', '特快', '普通']
    if train_type not in valid_types:
        return False, '车次类型必须是：高铁、动车、特快、普通'
    return True, ''

def validate_city_name(city_name):
    if city_name is None:
        return True, ''
    city_name = str(city_name).strip()
    if not city_name:
        return True, ''
    if len(city_name) > 50:
        return False, '城市名称不能超过50个字符'
    pattern = r'^[\u4e00-\u9fa5a-zA-Z0-9()（）\s]+$'
    if not re.match(pattern, city_name):
        return False, '城市名称包含非法字符'
    return True, ''

def validate_price(price):
    try:
        price_float = float(price)
        if price_float < 0 or price_float > 99999.99:
            return False, '价格必须在0到99999.99之间'
        return True, ''
    except (TypeError, ValueError):
        return False, '价格格式错误'

def validate_distance(distance):
    try:
        dist_float = float(distance)
        if dist_float < 0 or dist_float > 99999.9:
            return False, '里程必须在0到99999.9之间'
        return True, ''
    except (TypeError, ValueError):
        return False, '里程格式错误'

def validate_id_card(id_card):
    if not id_card:
        return False, '身份证号不能为空'
    id_card = str(id_card).strip()
    if len(id_card) != 18:
        return False, '身份证号必须为18位'
    pattern = r'^[1-9]\d{5}(18|19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{3}[\dXx]$'
    if not re.match(pattern, id_card):
        return False, '身份证号格式不正确'
    weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    check_codes = ['1', '0', 'X', '9', '8', '7', '6', '5', '4', '3', '2']
    try:
        total = sum(int(id_card[i]) * weights[i] for i in range(17))
        check_code = check_codes[total % 11]
        if id_card[17].upper() != check_code:
            return False, '身份证号校验失败'
    except (ValueError, IndexError):
        return False, '身份证号格式不正确'
    return True, ''

def validate_phone(phone):
    if phone is None or phone == '':
        return True, ''
    phone = str(phone).strip()
    if not phone:
        return True, ''
    pattern = r'^1[3-9]\d{9}$'
    if not re.match(pattern, phone):
        return False, '手机号格式不正确'
    return True, ''

def validate_passenger_name(name):
    if not name or not name.strip():
        return False, '乘客姓名不能为空'
    name = name.strip()
    if len(name) > 50:
        return False, '乘客姓名不能超过50个字符'
    pattern = r'^[\u4e00-\u9fa5a-zA-Z·]+$'
    if not re.match(pattern, name):
        return False, '乘客姓名包含非法字符'
    return True, ''

def validate_time_format(time_str):
    if not time_str:
        return False, '时间不能为空'
    pattern = r'^([01]?[0-9]|2[0-3]):[0-5][0-9]$'
    if not re.match(pattern, time_str):
        return False, '时间格式错误，请使用HH:MM格式'
    return True, ''

def validate_date_format(date_str):
    if not date_str:
        return False, '日期不能为空'
    try:
        datetime.strptime(date_str, '%Y-%m-%d')
        return True, ''
    except ValueError:
        return False, '日期格式错误，请使用YYYY-MM-DD格式'

def validate_total_seats(seats):
    try:
        seats_int = int(seats)
        if seats_int < 1 or seats_int > 9999:
            return False, '座位数必须在1到9999之间'
        return True, ''
    except (TypeError, ValueError):
        return False, '座位数格式错误'

def is_safe_filename(filename, allowed_extensions=None):
    if not filename:
        return False
    if '..' in filename or '/' in filename or '\\' in filename:
        return False
    if filename.startswith('.'):
        return False
    pattern = r'^[a-zA-Z0-9_\-\.]+$'
    if not re.match(pattern, filename):
        return False
    if allowed_extensions:
        ext = os.path.splitext(filename)[1].lower()
        if ext not in [e.lower() for e in allowed_extensions]:
            return False
    return True

def validate_order_number(order_number):
    if not order_number:
        return False, '订单号不能为空'
    order_number = str(order_number).strip()
    if len(order_number) > 30:
        return False, '订单号格式错误'
    pattern = r'^TK\d+$'
    if not re.match(pattern, order_number):
        return False, '订单号格式错误'
    return True, ''
