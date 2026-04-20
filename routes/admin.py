import os
import shutil
import re
from datetime import datetime, date, timedelta
from flask import Blueprint, request, jsonify, current_app
from models import db, Station, Train, TrainSchedule, DailySchedule, Seat, Order
from utils import (
    sanitize_string,
    validate_station_code,
    validate_station_name,
    validate_train_number,
    validate_train_type,
    validate_city_name,
    validate_price,
    validate_distance,
    validate_time_format,
    validate_date_format,
    validate_total_seats,
    is_safe_filename
)

admin_bp = Blueprint('admin', __name__)

MAX_GENERATE_DAYS = 30
ALLOWED_BACKUP_EXTENSIONS = ['.db']

@admin_bp.route('/stations', methods=['GET'])
def get_all_stations():
    try:
        stations = Station.query.order_by(Station.station_name).all()
        return jsonify({
            'success': True,
            'data': [station.to_dict() for station in stations],
            'count': len(stations)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '获取站点列表失败'}), 500

@admin_bp.route('/stations', methods=['POST'])
def add_station():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '无效的请求数据'}), 400
        
        station_code = data.get('station_code', '').strip().upper()
        station_name = data.get('station_name', '').strip()
        city = data.get('city', '').strip()
        province = data.get('province', '').strip()
        
        valid, msg = validate_station_code(station_code)
        if not valid:
            return jsonify({'success': False, 'message': msg}), 400
        
        valid, msg = validate_station_name(station_name)
        if not valid:
            return jsonify({'success': False, 'message': msg}), 400
        
        valid, msg = validate_city_name(city)
        if not valid:
            return jsonify({'success': False, 'message': msg}), 400
        
        valid, msg = validate_city_name(province)
        if not valid:
            return jsonify({'success': False, 'message': msg}), 400
        
        existing = Station.query.filter_by(station_code=station_code).first()
        if existing:
            return jsonify({'success': False, 'message': '站点代码已存在'}), 400
        
        station = Station(
            station_code=station_code,
            station_name=sanitize_string(station_name, 50),
            city=sanitize_string(city, 50),
            province=sanitize_string(province, 50),
            is_active=True
        )
        
        db.session.add(station)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '站点添加成功',
            'data': station.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': '添加站点失败'}), 500

@admin_bp.route('/stations/<int:station_id>', methods=['PUT'])
def update_station(station_id):
    try:
        station = Station.query.get(station_id)
        if not station:
            return jsonify({'success': False, 'message': '站点不存在'}), 404
        
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '无效的请求数据'}), 400
        
        if 'station_name' in data:
            station_name = data['station_name'].strip()
            valid, msg = validate_station_name(station_name)
            if not valid:
                return jsonify({'success': False, 'message': msg}), 400
            station.station_name = sanitize_string(station_name, 50)
        
        if 'city' in data:
            city = data['city'].strip() if data['city'] else ''
            valid, msg = validate_city_name(city)
            if not valid:
                return jsonify({'success': False, 'message': msg}), 400
            station.city = sanitize_string(city, 50)
        
        if 'province' in data:
            province = data['province'].strip() if data['province'] else ''
            valid, msg = validate_city_name(province)
            if not valid:
                return jsonify({'success': False, 'message': msg}), 400
            station.province = sanitize_string(province, 50)
        
        if 'is_active' in data:
            if isinstance(data['is_active'], bool):
                station.is_active = data['is_active']
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '站点更新成功',
            'data': station.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': '更新站点失败'}), 500

@admin_bp.route('/stations/<int:station_id>', methods=['DELETE'])
def delete_station(station_id):
    try:
        station = Station.query.get(station_id)
        if not station:
            return jsonify({'success': False, 'message': '站点不存在'}), 404
        
        schedule_count = TrainSchedule.query.filter(
            db.or_(
                TrainSchedule.departure_station_id == station_id,
                TrainSchedule.arrival_station_id == station_id
            )
        ).count()
        
        if schedule_count > 0:
            return jsonify({
                'success': False,
                'message': f'该站点已关联{schedule_count}条车次路线，无法删除'
            }), 400
        
        db.session.delete(station)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '站点删除成功'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': '删除站点失败'}), 500

@admin_bp.route('/trains', methods=['GET'])
def get_all_trains():
    try:
        trains = Train.query.order_by(Train.train_number).all()
        return jsonify({
            'success': True,
            'data': [train.to_dict() for train in trains],
            'count': len(trains)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '获取车次列表失败'}), 500

@admin_bp.route('/trains', methods=['POST'])
def add_train():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '无效的请求数据'}), 400
        
        train_number = data.get('train_number', '').strip().upper()
        train_type = data.get('train_type', '普通')
        total_seats = data.get('total_seats', 100)
        
        valid, msg = validate_train_number(train_number)
        if not valid:
            return jsonify({'success': False, 'message': msg}), 400
        
        valid, msg = validate_train_type(train_type)
        if not valid:
            return jsonify({'success': False, 'message': msg}), 400
        
        valid, msg = validate_total_seats(total_seats)
        if not valid:
            return jsonify({'success': False, 'message': msg}), 400
        
        existing = Train.query.filter_by(train_number=train_number).first()
        if existing:
            return jsonify({'success': False, 'message': '车次号已存在'}), 400
        
        train = Train(
            train_number=train_number,
            train_type=train_type,
            total_seats=int(total_seats),
            is_active=True
        )
        
        db.session.add(train)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '车次添加成功',
            'data': train.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': '添加车次失败'}), 500

@admin_bp.route('/trains/<int:train_id>', methods=['PUT'])
def update_train(train_id):
    try:
        train = Train.query.get(train_id)
        if not train:
            return jsonify({'success': False, 'message': '车次不存在'}), 404
        
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '无效的请求数据'}), 400
        
        if 'train_type' in data:
            valid, msg = validate_train_type(data['train_type'])
            if not valid:
                return jsonify({'success': False, 'message': msg}), 400
            train.train_type = data['train_type']
        
        if 'total_seats' in data:
            valid, msg = validate_total_seats(data['total_seats'])
            if not valid:
                return jsonify({'success': False, 'message': msg}), 400
            train.total_seats = int(data['total_seats'])
        
        if 'is_active' in data:
            if isinstance(data['is_active'], bool):
                train.is_active = data['is_active']
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '车次更新成功',
            'data': train.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': '更新车次失败'}), 500

@admin_bp.route('/trains/<int:train_id>', methods=['DELETE'])
def delete_train(train_id):
    try:
        train = Train.query.get(train_id)
        if not train:
            return jsonify({'success': False, 'message': '车次不存在'}), 404
        
        schedule_count = TrainSchedule.query.filter_by(train_id=train_id).count()
        if schedule_count > 0:
            return jsonify({
                'success': False,
                'message': f'该车次已关联{schedule_count}条路线，无法删除'
            }), 400
        
        db.session.delete(train)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '车次删除成功'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': '删除车次失败'}), 500

@admin_bp.route('/schedules', methods=['GET'])
def get_all_schedules():
    try:
        train_number = request.args.get('train_number', '').strip()
        
        query = TrainSchedule.query.join(Train)
        
        if train_number:
            valid, msg = validate_train_number(train_number)
            if valid:
                query = query.filter(Train.train_number.contains(train_number))
        
        schedules = query.order_by(Train.train_number, TrainSchedule.departure_time).all()
        
        return jsonify({
            'success': True,
            'data': [schedule.to_dict() for schedule in schedules],
            'count': len(schedules)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '获取路线列表失败'}), 500

@admin_bp.route('/schedules', methods=['POST'])
def add_schedule():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '无效的请求数据'}), 400
        
        train_number = data.get('train_number', '').strip().upper()
        departure_station_code = data.get('departure_station_code', '').strip().upper()
        arrival_station_code = data.get('arrival_station_code', '').strip().upper()
        departure_time = data.get('departure_time', '').strip()
        arrival_time = data.get('arrival_time', '').strip()
        price = data.get('price', 0.0)
        distance_km = data.get('distance_km', 0.0)
        
        if not all([train_number, departure_station_code, arrival_station_code, departure_time, arrival_time]):
            return jsonify({'success': False, 'message': '缺少必要参数'}), 400
        
        valid, msg = validate_train_number(train_number)
        if not valid:
            return jsonify({'success': False, 'message': msg}), 400
        
        valid, msg = validate_station_code(departure_station_code)
        if not valid:
            return jsonify({'success': False, 'message': '出发站' + msg}), 400
        
        valid, msg = validate_station_code(arrival_station_code)
        if not valid:
            return jsonify({'success': False, 'message': '到达站' + msg}), 400
        
        valid, msg = validate_time_format(departure_time)
        if not valid:
            return jsonify({'success': False, 'message': '出发时间' + msg}), 400
        
        valid, msg = validate_time_format(arrival_time)
        if not valid:
            return jsonify({'success': False, 'message': '到达时间' + msg}), 400
        
        valid, msg = validate_price(price)
        if not valid:
            return jsonify({'success': False, 'message': '票价' + msg}), 400
        
        valid, msg = validate_distance(distance_km)
        if not valid:
            return jsonify({'success': False, 'message': '里程' + msg}), 400
        
        if departure_station_code == arrival_station_code:
            return jsonify({'success': False, 'message': '出发站和到达站不能相同'}), 400
        
        train = Train.query.filter_by(train_number=train_number).first()
        if not train:
            return jsonify({'success': False, 'message': '车次不存在'}), 404
        
        departure_station = Station.query.filter_by(station_code=departure_station_code).first()
        arrival_station = Station.query.filter_by(station_code=arrival_station_code).first()
        
        if not departure_station or not arrival_station:
            return jsonify({'success': False, 'message': '站点代码无效'}), 404
        
        try:
            dep_time = datetime.strptime(departure_time, '%H:%M')
            arr_time = datetime.strptime(arrival_time, '%H:%M')
            duration = int((arr_time - dep_time).total_seconds() / 60)
            if duration < 0:
                duration += 24 * 60
        except ValueError:
            return jsonify({'success': False, 'message': '时间格式错误'}), 400
        
        schedule = TrainSchedule(
            train_id=train.id,
            departure_station_id=departure_station.id,
            arrival_station_id=arrival_station.id,
            departure_time=departure_time,
            arrival_time=arrival_time,
            duration_minutes=duration,
            price=float(price),
            distance_km=float(distance_km),
            is_active=True
        )
        
        db.session.add(schedule)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '车次路线添加成功',
            'data': schedule.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': '添加路线失败'}), 500

@admin_bp.route('/schedules/<int:schedule_id>', methods=['PUT'])
def update_schedule(schedule_id):
    try:
        schedule = TrainSchedule.query.get(schedule_id)
        if not schedule:
            return jsonify({'success': False, 'message': '路线不存在'}), 404
        
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '无效的请求数据'}), 400
        
        if 'departure_time' in data:
            valid, msg = validate_time_format(data['departure_time'])
            if not valid:
                return jsonify({'success': False, 'message': '出发时间' + msg}), 400
            schedule.departure_time = data['departure_time']
        
        if 'arrival_time' in data:
            valid, msg = validate_time_format(data['arrival_time'])
            if not valid:
                return jsonify({'success': False, 'message': '到达时间' + msg}), 400
            schedule.arrival_time = data['arrival_time']
        
        if 'price' in data:
            valid, msg = validate_price(data['price'])
            if not valid:
                return jsonify({'success': False, 'message': '票价' + msg}), 400
            schedule.price = float(data['price'])
        
        if 'distance_km' in data:
            valid, msg = validate_distance(data['distance_km'])
            if not valid:
                return jsonify({'success': False, 'message': '里程' + msg}), 400
            schedule.distance_km = float(data['distance_km'])
        
        if 'is_active' in data:
            if isinstance(data['is_active'], bool):
                schedule.is_active = data['is_active']
        
        if 'departure_time' in data or 'arrival_time' in data:
            try:
                dep_time = datetime.strptime(schedule.departure_time, '%H:%M')
                arr_time = datetime.strptime(schedule.arrival_time, '%H:%M')
                duration = int((arr_time - dep_time).total_seconds() / 60)
                if duration < 0:
                    duration += 24 * 60
                schedule.duration_minutes = duration
            except ValueError:
                pass
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '路线更新成功',
            'data': schedule.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': '更新路线失败'}), 500

@admin_bp.route('/schedules/<int:schedule_id>', methods=['DELETE'])
def delete_schedule(schedule_id):
    try:
        schedule = TrainSchedule.query.get(schedule_id)
        if not schedule:
            return jsonify({'success': False, 'message': '路线不存在'}), 404
        
        daily_count = DailySchedule.query.filter_by(schedule_id=schedule_id).count()
        if daily_count > 0:
            return jsonify({
                'success': False,
                'message': f'该路线已关联{daily_count}个日期班次，无法删除'
            }), 400
        
        db.session.delete(schedule)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '路线删除成功'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': '删除路线失败'}), 500

@admin_bp.route('/generate_daily_schedules', methods=['POST'])
def generate_daily_schedules():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '无效的请求数据'}), 400
        
        start_date = data.get('start_date', '').strip()
        end_date = data.get('end_date', '').strip()
        schedule_id = data.get('schedule_id')
        
        valid, msg = validate_date_format(start_date)
        if not valid:
            return jsonify({'success': False, 'message': '开始日期' + msg}), 400
        
        valid, msg = validate_date_format(end_date)
        if not valid:
            return jsonify({'success': False, 'message': '结束日期' + msg}), 400
        
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d').date()
            end_dt = datetime.strptime(end_date, '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'success': False, 'message': '日期格式错误'}), 400
        
        if start_dt > end_dt:
            return jsonify({'success': False, 'message': '开始日期不能晚于结束日期'}), 400
        
        day_diff = (end_dt - start_dt).days + 1
        if day_diff > MAX_GENERATE_DAYS:
            return jsonify({'success': False, 'message': f'生成日期范围不能超过{MAX_GENERATE_DAYS}天'}), 400
        
        query = TrainSchedule.query.filter_by(is_active=True)
        if schedule_id:
            try:
                schedule_id_int = int(schedule_id)
                query = query.filter_by(id=schedule_id_int)
            except (ValueError, TypeError):
                return jsonify({'success': False, 'message': '路线ID格式错误'}), 400
        
        schedules = query.all()
        
        if not schedules:
            return jsonify({'success': False, 'message': '没有找到可生成的车次路线'}), 400
        
        generated_count = 0
        for schedule in schedules:
            current_dt = start_dt
            while current_dt <= end_dt:
                existing = DailySchedule.query.filter_by(
                    schedule_id=schedule.id,
                    travel_date=current_dt
                ).first()
                
                if not existing:
                    daily_schedule = DailySchedule(
                        schedule_id=schedule.id,
                        travel_date=current_dt,
                        available_seats=schedule.train.total_seats if schedule.train else 0,
                        is_cancelled=False
                    )
                    db.session.add(daily_schedule)
                    
                    db.session.flush()
                    
                    total_seats = schedule.train.total_seats if schedule.train else 100
                    carriages = (total_seats + 19) // 20
                    
                    seat_number = 1
                    for carriage in range(1, carriages + 1):
                        seats_in_carriage = min(20, total_seats - (carriage - 1) * 20)
                        for _ in range(seats_in_carriage):
                            seat = Seat(
                                daily_schedule_id=daily_schedule.id,
                                seat_number=f'{carriage:02d}{seat_number:02d}',
                                seat_type='普通座' if carriage <= 5 else '商务座',
                                carriage_number=carriage,
                                is_available=True
                            )
                            db.session.add(seat)
                            seat_number += 1
                    
                    generated_count += 1
                
                current_dt += timedelta(days=1)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'成功生成{generated_count}个日期班次',
            'generated_count': generated_count
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': '生成班次失败'}), 500

@admin_bp.route('/backup', methods=['POST'])
def backup_database():
    try:
        backup_dir = current_app.config.get('UPLOAD_FOLDER', 'backups')
        if not os.path.exists(backup_dir):
            os.makedirs(backup_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_filename = f'backup_{timestamp}.db'
        
        if not is_safe_filename(backup_filename, ALLOWED_BACKUP_EXTENSIONS):
            return jsonify({'success': False, 'message': '备份文件名无效'}), 400
        
        backup_path = os.path.join(backup_dir, backup_filename)
        
        db_path = current_app.config['SQLALCHEMY_DATABASE_URI'].replace('sqlite:///', '')
        db_path = os.path.abspath(db_path)
        
        if not os.path.exists(db_path):
            return jsonify({'success': False, 'message': '数据库文件不存在'}), 404
        
        shutil.copy2(db_path, backup_path)
        
        return jsonify({
            'success': True,
            'message': '数据库备份成功',
            'backup_file': backup_filename
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '备份失败'}), 500

@admin_bp.route('/backups', methods=['GET'])
def list_backups():
    try:
        backup_dir = current_app.config.get('UPLOAD_FOLDER', 'backups')
        if not os.path.exists(backup_dir):
            return jsonify({
                'success': True,
                'data': [],
                'count': 0
            })
        
        backups = []
        for filename in os.listdir(backup_dir):
            if filename.endswith('.db') and is_safe_filename(filename, ALLOWED_BACKUP_EXTENSIONS):
                filepath = os.path.join(backup_dir, filename)
                stat = os.stat(filepath)
                backups.append({
                    'filename': filename,
                    'size': stat.st_size,
                    'created_at': datetime.fromtimestamp(stat.st_ctime).isoformat()
                })
        
        backups.sort(key=lambda x: x['created_at'], reverse=True)
        
        return jsonify({
            'success': True,
            'data': backups,
            'count': len(backups)
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '获取备份列表失败'}), 500

@admin_bp.route('/restore/<filename>', methods=['POST'])
def restore_database(filename):
    try:
        if not is_safe_filename(filename, ALLOWED_BACKUP_EXTENSIONS):
            return jsonify({'success': False, 'message': '无效的备份文件名'}), 400
        
        backup_dir = current_app.config.get('UPLOAD_FOLDER', 'backups')
        backup_path = os.path.join(backup_dir, filename)
        
        backup_dir_abs = os.path.abspath(backup_dir)
        backup_path_abs = os.path.abspath(backup_path)
        
        if not backup_path_abs.startswith(backup_dir_abs + os.sep):
            return jsonify({'success': False, 'message': '非法的文件路径'}), 400
        
        if not os.path.exists(backup_path):
            return jsonify({'success': False, 'message': '备份文件不存在'}), 404
        
        db_path = current_app.config['SQLALCHEMY_DATABASE_URI'].replace('sqlite:///', '')
        db_path = os.path.abspath(db_path)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        restore_backup = os.path.join(backup_dir, f'restore_before_{timestamp}.db')
        if os.path.exists(db_path):
            shutil.copy2(db_path, restore_backup)
        
        shutil.copy2(backup_path, db_path)
        
        return jsonify({
            'success': True,
            'message': '数据库恢复成功',
            'restored_from': filename
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '恢复失败'}), 500

@admin_bp.route('/statistics', methods=['GET'])
def get_statistics():
    try:
        station_count = Station.query.filter_by(is_active=True).count()
        train_count = Train.query.filter_by(is_active=True).count()
        schedule_count = TrainSchedule.query.filter_by(is_active=True).count()
        
        today = date.today()
        today_daily = DailySchedule.query.filter_by(travel_date=today, is_cancelled=False).count()
        
        order_count = Order.query.count()
        paid_count = Order.query.filter(Order.status.in_(['已支付', '已完成'])).count()
        
        total_amount = db.session.query(
            db.func.sum(Order.total_amount)
        ).filter(Order.status.in_(['已支付', '已完成'])).scalar() or 0
        
        return jsonify({
            'success': True,
            'data': {
                'stations': station_count,
                'trains': train_count,
                'schedules': schedule_count,
                'today_departures': today_daily,
                'total_orders': order_count,
                'paid_orders': paid_count,
                'total_revenue': round(total_amount, 2)
            }
        })
    except Exception as e:
        return jsonify({'success': False, 'message': '获取统计数据失败'}), 500
