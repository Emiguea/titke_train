import random
from datetime import datetime, date
from flask import Blueprint, request, jsonify
from models import db, DailySchedule, Seat, Order, TrainSchedule, TransferOrder, TransferOrderItem
from utils import (
    sanitize_string,
    validate_id_card,
    validate_phone,
    validate_passenger_name,
    validate_order_number,
    logger,
    handle_db_error,
    handle_api_route,
    APIError
)

booking_bp = Blueprint('booking', __name__)

def generate_order_number():
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_num = str(random.randint(1000, 9999))
    return f'TK{timestamp}{random_num}'

def generate_transfer_order_number():
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    random_num = str(random.randint(1000, 9999))
    return f'TF{timestamp}{random_num}'

@booking_bp.route('/select_seat', methods=['POST'])
@handle_api_route
def select_seat():
    data = request.get_json()
    if not data:
        raise APIError('无效的请求数据', 400, 'INVALID_REQUEST')
    
    daily_schedule_id = data.get('daily_schedule_id')
    seat_id = data.get('seat_id')
    passenger_name = data.get('passenger_name', '').strip()
    passenger_id_card = data.get('passenger_id_card', '').strip()
    passenger_phone = data.get('passenger_phone', '').strip()
    
    if not all([daily_schedule_id, seat_id, passenger_name, passenger_id_card]):
        raise APIError('缺少必要参数', 400, 'MISSING_PARAMS')
    
    try:
        daily_schedule_id = int(daily_schedule_id)
        seat_id = int(seat_id)
    except (ValueError, TypeError):
        raise APIError('参数格式错误', 400, 'INVALID_PARAM')
    
    valid, msg = validate_passenger_name(passenger_name)
    if not valid:
        raise APIError(msg, 400, 'INVALID_NAME')
    
    valid, msg = validate_id_card(passenger_id_card)
    if not valid:
        raise APIError(msg, 400, 'INVALID_ID_CARD')
    
    if passenger_phone:
        valid, msg = validate_phone(passenger_phone)
        if not valid:
            raise APIError(msg, 400, 'INVALID_PHONE')
    
    daily_schedule = DailySchedule.query.get(daily_schedule_id)
    if not daily_schedule:
        raise APIError('未找到对应的班次信息', 404, 'SCHEDULE_NOT_FOUND')
    
    if daily_schedule.is_cancelled:
        raise APIError('该班次已取消', 400, 'SCHEDULE_CANCELLED')
    
    seat = Seat.query.get(seat_id)
    if not seat:
        raise APIError('未找到该座位', 404, 'SEAT_NOT_FOUND')
    
    if seat.daily_schedule_id != daily_schedule_id:
        raise APIError('该座位不属于此班次', 400, 'SEAT_MISMATCH')
    
    if not seat.is_available:
        raise APIError('该座位已被占用', 400, 'SEAT_UNAVAILABLE')
    
    existing_order = Order.query.filter_by(
        passenger_id_card=passenger_id_card,
        daily_schedule_id=daily_schedule_id,
        status='待支付'
    ).first()
    
    if existing_order:
        raise APIError('您已有待支付的订单，请先完成支付或取消订单', 400, 'PENDING_ORDER_EXISTS')
    
    existing_order = Order.query.filter_by(
        passenger_id_card=passenger_id_card,
        daily_schedule_id=daily_schedule_id
    ).filter(Order.status.in_(['已支付', '已完成'])).first()
    
    if existing_order:
        raise APIError('您已购买过该班次的车票', 400, 'TICKET_EXISTS')
    
    schedule = TrainSchedule.query.get(daily_schedule.schedule_id)
    price = schedule.price if schedule else 0.0
    
    order = Order(
        order_number=generate_order_number(),
        daily_schedule_id=daily_schedule_id,
        seat_id=seat_id,
        passenger_name=sanitize_string(passenger_name, 50),
        passenger_id_card=passenger_id_card,
        passenger_phone=sanitize_string(passenger_phone, 11),
        total_amount=price,
        status='待支付'
    )
    
    seat.is_available = False
    
    db.session.add(order)
    db.session.commit()
    
    logger.info(f'订单创建成功: {order.order_number}, 乘客: {passenger_name}')
    
    return jsonify({
        'success': True,
        'message': '座位选择成功，订单已创建',
        'data': order.to_dict()
    })

@booking_bp.route('/transfer', methods=['POST'])
@handle_api_route
def create_transfer_order():
    data = request.get_json()
    if not data:
        raise APIError('无效的请求数据', 400, 'INVALID_REQUEST')
    
    legs = data.get('legs', [])
    passenger_name = data.get('passenger_name', '').strip()
    passenger_id_card = data.get('passenger_id_card', '').strip()
    passenger_phone = data.get('passenger_phone', '').strip()
    
    if not legs or len(legs) < 1:
        raise APIError('缺少行程信息', 400, 'MISSING_LEGS')
    
    if not all([passenger_name, passenger_id_card]):
        raise APIError('缺少必要参数', 400, 'MISSING_PARAMS')
    
    valid, msg = validate_passenger_name(passenger_name)
    if not valid:
        raise APIError(msg, 400, 'INVALID_NAME')
    
    valid, msg = validate_id_card(passenger_id_card)
    if not valid:
        raise APIError(msg, 400, 'INVALID_ID_CARD')
    
    if passenger_phone:
        valid, msg = validate_phone(passenger_phone)
        if not valid:
            raise APIError(msg, 400, 'INVALID_PHONE')
    
    sub_orders = []
    total_amount = 0.0
    
    try:
        for leg in legs:
            daily_schedule_id = leg.get('daily_schedule_id')
            seat_id = leg.get('seat_id')
            
            if not all([daily_schedule_id, seat_id]):
                raise APIError('行程信息不完整', 400, 'INVALID_LEG')
            
            try:
                daily_schedule_id = int(daily_schedule_id)
                seat_id = int(seat_id)
            except (ValueError, TypeError):
                raise APIError('行程参数格式错误', 400, 'INVALID_LEG_PARAM')
            
            daily_schedule = DailySchedule.query.get(daily_schedule_id)
            if not daily_schedule:
                raise APIError('未找到对应的班次信息', 404, 'SCHEDULE_NOT_FOUND')
            
            if daily_schedule.is_cancelled:
                raise APIError('该班次已取消', 400, 'SCHEDULE_CANCELLED')
            
            seat = Seat.query.get(seat_id)
            if not seat:
                raise APIError('未找到该座位', 404, 'SEAT_NOT_FOUND')
            
            if seat.daily_schedule_id != daily_schedule_id:
                raise APIError('该座位不属于此班次', 400, 'SEAT_MISMATCH')
            
            if not seat.is_available:
                raise APIError('该座位已被占用', 400, 'SEAT_UNAVAILABLE')
            
            existing_order = Order.query.filter_by(
                passenger_id_card=passenger_id_card,
                daily_schedule_id=daily_schedule_id,
                status='待支付'
            ).first()
            
            if existing_order:
                raise APIError('您已有待支付的订单，请先完成支付或取消订单', 400, 'PENDING_ORDER_EXISTS')
            
            existing_order = Order.query.filter_by(
                passenger_id_card=passenger_id_card,
                daily_schedule_id=daily_schedule_id
            ).filter(Order.status.in_(['已支付', '已完成'])).first()
            
            if existing_order:
                raise APIError('您已购买过该班次的车票', 400, 'TICKET_EXISTS')
            
            schedule = TrainSchedule.query.get(daily_schedule.schedule_id)
            price = schedule.price if schedule else 0.0
            total_amount += price
            
            sub_order = Order(
                order_number=generate_order_number(),
                daily_schedule_id=daily_schedule_id,
                seat_id=seat_id,
                passenger_name=sanitize_string(passenger_name, 50),
                passenger_id_card=passenger_id_card,
                passenger_phone=sanitize_string(passenger_phone, 11),
                total_amount=price,
                status='待支付'
            )
            
            seat.is_available = False
            sub_orders.append(sub_order)
        
        transfer_order = TransferOrder(
            transfer_order_number=generate_transfer_order_number(),
            passenger_name=sanitize_string(passenger_name, 50),
            passenger_id_card=passenger_id_card,
            passenger_phone=sanitize_string(passenger_phone, 11),
            total_amount=total_amount,
            transfer_count=len(sub_orders) - 1,
            status='待支付'
        )
        
        db.session.add(transfer_order)
        db.session.flush()
        
        for idx, sub_order in enumerate(sub_orders):
            db.session.add(sub_order)
            db.session.flush()
            
            transfer_item = TransferOrderItem(
                transfer_order_id=transfer_order.id,
                sequence=idx + 1,
                order_id=sub_order.id,
                order_number=sub_order.order_number
            )
            db.session.add(transfer_item)
        
        db.session.commit()
        
        logger.info(f'中转订单创建成功: {transfer_order.transfer_order_number}, 乘客: {passenger_name}, 段数: {len(sub_orders)}')
        
        return jsonify({
            'success': True,
            'message': '中转订单创建成功',
            'data': transfer_order.to_dict()
        })
        
    except APIError:
        db.session.rollback()
        raise
    except Exception as e:
        db.session.rollback()
        logger.error(f'创建中转订单失败: {str(e)}')
        return handle_db_error(e, '创建中转订单')

@booking_bp.route('/order/<string:order_number>', methods=['GET'])
@handle_api_route
def get_order(order_number):
    valid, msg = validate_order_number(order_number)
    if not valid:
        raise APIError('订单号格式错误', 400, 'INVALID_ORDER_NUMBER')
    
    order = Order.query.filter_by(order_number=order_number).first()
    if not order:
        raise APIError('订单不存在', 404, 'ORDER_NOT_FOUND')
    
    return jsonify({
        'success': True,
        'data': order.to_dict()
    })

@booking_bp.route('/transfer/<string:transfer_order_number>', methods=['GET'])
@handle_api_route
def get_transfer_order(transfer_order_number):
    transfer_order = TransferOrder.query.filter_by(transfer_order_number=transfer_order_number).first()
    if not transfer_order:
        raise APIError('中转订单不存在', 404, 'TRANSFER_ORDER_NOT_FOUND')
    
    return jsonify({
        'success': True,
        'data': transfer_order.to_dict()
    })

@booking_bp.route('/order/<string:order_number>/pay', methods=['POST'])
@handle_api_route
def pay_order(order_number):
    valid, msg = validate_order_number(order_number)
    if not valid:
        raise APIError('订单号格式错误', 400, 'INVALID_ORDER_NUMBER')
    
    order = Order.query.filter_by(order_number=order_number).first()
    if not order:
        raise APIError('订单不存在', 404, 'ORDER_NOT_FOUND')
    
    if order.status != '待支付':
        raise APIError(f'订单状态为"{order.status}"，无法支付', 400, 'INVALID_STATUS')
    
    order.status = '已支付'
    order.payment_time = datetime.utcnow()
    
    db.session.commit()
    
    logger.info(f'订单支付成功: {order_number}')
    
    return jsonify({
        'success': True,
        'message': '支付成功',
        'data': order.to_dict()
    })

@booking_bp.route('/transfer/<string:transfer_order_number>/pay', methods=['POST'])
@handle_api_route
def pay_transfer_order(transfer_order_number):
    transfer_order = TransferOrder.query.filter_by(transfer_order_number=transfer_order_number).first()
    if not transfer_order:
        raise APIError('中转订单不存在', 404, 'TRANSFER_ORDER_NOT_FOUND')
    
    if transfer_order.status != '待支付':
        raise APIError(f'订单状态为"{transfer_order.status}"，无法支付', 400, 'INVALID_STATUS')
    
    transfer_order.status = '已支付'
    transfer_order.payment_time = datetime.utcnow()
    
    for item in transfer_order.items:
        if item.order and item.order.status == '待支付':
            item.order.status = '已支付'
            item.order.payment_time = datetime.utcnow()
    
    db.session.commit()
    
    logger.info(f'中转订单支付成功: {transfer_order_number}')
    
    return jsonify({
        'success': True,
        'message': '支付成功',
        'data': transfer_order.to_dict()
    })

@booking_bp.route('/order/<string:order_number>/cancel', methods=['POST'])
@handle_api_route
def cancel_order(order_number):
    valid, msg = validate_order_number(order_number)
    if not valid:
        raise APIError('订单号格式错误', 400, 'INVALID_ORDER_NUMBER')
    
    order = Order.query.filter_by(order_number=order_number).first()
    if not order:
        raise APIError('订单不存在', 404, 'ORDER_NOT_FOUND')
    
    if order.status == '已完成':
        raise APIError('已完成的订单无法取消', 400, 'INVALID_STATUS')
    
    if order.status == '已取消':
        raise APIError('订单已取消', 400, 'ALREADY_CANCELLED')
    
    if order.seat:
        order.seat.is_available = True
    
    order.status = '已取消'
    db.session.commit()
    
    logger.info(f'订单取消成功: {order_number}')
    
    return jsonify({
        'success': True,
        'message': '订单已取消',
        'data': order.to_dict()
    })

@booking_bp.route('/transfer/<string:transfer_order_number>/cancel', methods=['POST'])
@handle_api_route
def cancel_transfer_order(transfer_order_number):
    transfer_order = TransferOrder.query.filter_by(transfer_order_number=transfer_order_number).first()
    if not transfer_order:
        raise APIError('中转订单不存在', 404, 'TRANSFER_ORDER_NOT_FOUND')
    
    if transfer_order.status == '已完成':
        raise APIError('已完成的订单无法取消', 400, 'INVALID_STATUS')
    
    if transfer_order.status == '已取消':
        raise APIError('订单已取消', 400, 'ALREADY_CANCELLED')
    
    transfer_order.status = '已取消'
    
    for item in transfer_order.items:
        if item.order:
            if item.order.seat:
                item.order.seat.is_available = True
            if item.order.status != '已取消' and item.order.status != '已完成':
                item.order.status = '已取消'
    
    db.session.commit()
    
    logger.info(f'中转订单取消成功: {transfer_order_number}')
    
    return jsonify({
        'success': True,
        'message': '订单已取消',
        'data': transfer_order.to_dict()
    })

@booking_bp.route('/orders', methods=['GET'])
@handle_api_route
def get_orders():
    passenger_id_card = request.args.get('passenger_id_card', '').strip()
    status = request.args.get('status', '').strip()
    order_number = request.args.get('order_number', '').strip()
    
    all_orders = []
    
    query = Order.query
    
    if passenger_id_card:
        valid, msg = validate_id_card(passenger_id_card)
        if valid:
            query = query.filter_by(passenger_id_card=passenger_id_card)
    
    if status:
        valid_statuses = ['待支付', '已支付', '已完成', '已取消', '已退款']
        if status in valid_statuses:
            query = query.filter_by(status=status)
    
    if order_number:
        valid, msg = validate_order_number(order_number)
        if valid:
            query = query.filter(Order.order_number.contains(order_number))
    
    orders = query.order_by(Order.created_at.desc()).all()
    all_orders.extend([order.to_dict() for order in orders])
    
    transfer_query = TransferOrder.query
    
    if passenger_id_card:
        valid, msg = validate_id_card(passenger_id_card)
        if valid:
            transfer_query = transfer_query.filter_by(passenger_id_card=passenger_id_card)
    
    if status:
        valid_statuses = ['待支付', '已支付', '已完成', '已取消', '已退款']
        if status in valid_statuses:
            transfer_query = transfer_query.filter_by(status=status)
    
    if order_number:
        transfer_query = transfer_query.filter(TransferOrder.transfer_order_number.contains(order_number))
    
    transfer_orders = transfer_query.order_by(TransferOrder.created_at.desc()).all()
    all_orders.extend([order.to_dict() for order in transfer_orders])
    
    all_orders.sort(key=lambda x: x.get('created_at', ''), reverse=True)
    
    return jsonify({
        'success': True,
        'data': all_orders,
        'count': len(all_orders)
    })

@booking_bp.route('/order/<string:order_number>/refund', methods=['POST'])
@handle_api_route
def refund_order(order_number):
    valid, msg = validate_order_number(order_number)
    if not valid:
        raise APIError('订单号格式错误', 400, 'INVALID_ORDER_NUMBER')
    
    order = Order.query.filter_by(order_number=order_number).first()
    if not order:
        raise APIError('订单不存在', 404, 'ORDER_NOT_FOUND')
    
    if order.status != '已支付':
        raise APIError(f'订单状态为"{order.status}"，无法申请退款', 400, 'INVALID_STATUS')
    
    if order.seat:
        order.seat.is_available = True
    
    order.status = '已退款'
    db.session.commit()
    
    logger.info(f'订单退款成功: {order_number}')
    
    return jsonify({
        'success': True,
        'message': '退款成功',
        'data': order.to_dict()
    })

@booking_bp.route('/transfer/<string:transfer_order_number>/refund', methods=['POST'])
@handle_api_route
def refund_transfer_order(transfer_order_number):
    transfer_order = TransferOrder.query.filter_by(transfer_order_number=transfer_order_number).first()
    if not transfer_order:
        raise APIError('中转订单不存在', 404, 'TRANSFER_ORDER_NOT_FOUND')
    
    if transfer_order.status != '已支付':
        raise APIError(f'订单状态为"{transfer_order.status}"，无法申请退款', 400, 'INVALID_STATUS')
    
    transfer_order.status = '已退款'
    
    for item in transfer_order.items:
        if item.order:
            if item.order.seat:
                item.order.seat.is_available = True
            if item.order.status == '已支付':
                item.order.status = '已退款'
    
    db.session.commit()
    
    logger.info(f'中转订单退款成功: {transfer_order_number}')
    
    return jsonify({
        'success': True,
        'message': '退款成功',
        'data': transfer_order.to_dict()
    })
