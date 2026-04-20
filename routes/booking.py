from datetime import datetime, date
from flask import Blueprint, request, jsonify
from models import db, DailySchedule, Seat, Order, TrainSchedule

booking_bp = Blueprint('booking', __name__)

def generate_order_number():
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    import random
    random_num = str(random.randint(1000, 9999))
    return f'TK{timestamp}{random_num}'

@booking_bp.route('/select_seat', methods=['POST'])
def select_seat():
    try:
        data = request.get_json()
        daily_schedule_id = data.get('daily_schedule_id')
        seat_id = data.get('seat_id')
        passenger_name = data.get('passenger_name')
        passenger_id_card = data.get('passenger_id_card')
        passenger_phone = data.get('passenger_phone', '')
        
        if not all([daily_schedule_id, seat_id, passenger_name, passenger_id_card]):
            return jsonify({
                'success': False,
                'message': '缺少必要参数'
            }), 400
        
        daily_schedule = DailySchedule.query.get(daily_schedule_id)
        if not daily_schedule:
            return jsonify({
                'success': False,
                'message': '未找到对应的班次信息'
            }), 404
        
        if daily_schedule.is_cancelled:
            return jsonify({
                'success': False,
                'message': '该班次已取消'
            }), 400
        
        seat = Seat.query.get(seat_id)
        if not seat:
            return jsonify({
                'success': False,
                'message': '未找到该座位'
            }), 404
        
        if seat.daily_schedule_id != daily_schedule_id:
            return jsonify({
                'success': False,
                'message': '该座位不属于此班次'
            }), 400
        
        if not seat.is_available:
            return jsonify({
                'success': False,
                'message': '该座位已被占用'
            }), 400
        
        existing_order = Order.query.filter_by(
            passenger_id_card=passenger_id_card,
            daily_schedule_id=daily_schedule_id,
            status='待支付'
        ).first()
        
        if existing_order:
            return jsonify({
                'success': False,
                'message': '您已有待支付的订单，请先完成支付或取消订单',
                'order_number': existing_order.order_number
            }), 400
        
        existing_order = Order.query.filter_by(
            passenger_id_card=passenger_id_card,
            daily_schedule_id=daily_schedule_id
        ).filter(Order.status.in_(['已支付', '已完成'])).first()
        
        if existing_order:
            return jsonify({
                'success': False,
                'message': '您已购买过该班次的车票'
            }), 400
        
        schedule = TrainSchedule.query.get(daily_schedule.schedule_id)
        price = schedule.price if schedule else 0.0
        
        order = Order(
            order_number=generate_order_number(),
            daily_schedule_id=daily_schedule_id,
            seat_id=seat_id,
            passenger_name=passenger_name,
            passenger_id_card=passenger_id_card,
            passenger_phone=passenger_phone,
            total_amount=price,
            status='待支付'
        )
        
        seat.is_available = False
        
        db.session.add(order)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '座位选择成功，订单已创建',
            'data': order.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@booking_bp.route('/order/<string:order_number>', methods=['GET'])
def get_order(order_number):
    try:
        order = Order.query.filter_by(order_number=order_number).first()
        if not order:
            return jsonify({
                'success': False,
                'message': '订单不存在'
            }), 404
        
        return jsonify({
            'success': True,
            'data': order.to_dict()
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@booking_bp.route('/order/<string:order_number>/pay', methods=['POST'])
def pay_order(order_number):
    try:
        order = Order.query.filter_by(order_number=order_number).first()
        if not order:
            return jsonify({
                'success': False,
                'message': '订单不存在'
            }), 404
        
        if order.status != '待支付':
            return jsonify({
                'success': False,
                'message': f'订单状态为"{order.status}"，无法支付'
            }), 400
        
        order.status = '已支付'
        order.payment_time = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '支付成功',
            'data': order.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@booking_bp.route('/order/<string:order_number>/cancel', methods=['POST'])
def cancel_order(order_number):
    try:
        order = Order.query.filter_by(order_number=order_number).first()
        if not order:
            return jsonify({
                'success': False,
                'message': '订单不存在'
            }), 404
        
        if order.status == '已完成':
            return jsonify({
                'success': False,
                'message': '已完成的订单无法取消'
            }), 400
        
        if order.status == '已取消':
            return jsonify({
                'success': False,
                'message': '订单已取消'
            }), 400
        
        if order.seat:
            order.seat.is_available = True
        
        order.status = '已取消'
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '订单已取消',
            'data': order.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@booking_bp.route('/orders', methods=['GET'])
def get_orders():
    try:
        passenger_id_card = request.args.get('passenger_id_card', '')
        status = request.args.get('status', '')
        order_number = request.args.get('order_number', '')
        
        query = Order.query
        
        if passenger_id_card:
            query = query.filter_by(passenger_id_card=passenger_id_card)
        
        if status:
            query = query.filter_by(status=status)
        
        if order_number:
            query = query.filter(Order.order_number.contains(order_number))
        
        orders = query.order_by(Order.created_at.desc()).all()
        
        return jsonify({
            'success': True,
            'data': [order.to_dict() for order in orders],
            'count': len(orders)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@booking_bp.route('/order/<string:order_number>/refund', methods=['POST'])
def refund_order(order_number):
    try:
        order = Order.query.filter_by(order_number=order_number).first()
        if not order:
            return jsonify({
                'success': False,
                'message': '订单不存在'
            }), 404
        
        if order.status != '已支付':
            return jsonify({
                'success': False,
                'message': f'订单状态为"{order.status}"，无法申请退款'
            }), 400
        
        if order.seat:
            order.seat.is_available = True
        
        order.status = '已退款'
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '退款成功',
            'data': order.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
