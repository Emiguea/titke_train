from datetime import datetime, date, timedelta
from app import create_app
from models import db, Station, Train, TrainSchedule, DailySchedule, Seat

def init_test_data():
    app = create_app()
    with app.app_context():
        print("开始初始化测试数据...")
        
        stations = [
            {'code': 'BJP', 'name': '北京', 'city': '北京', 'province': '北京市'},
            {'code': 'SHH', 'name': '上海', 'city': '上海', 'province': '上海市'},
            {'code': 'GZG', 'name': '广州', 'city': '广州', 'province': '广东省'},
            {'code': 'SZQ', 'name': '深圳', 'city': '深圳', 'province': '广东省'},
            {'code': 'TJN', 'name': '天津', 'city': '天津', 'province': '天津市'},
            {'code': 'CQW', 'name': '重庆', 'city': '重庆', 'province': '重庆市'},
            {'code': 'WXN', 'name': '武汉', 'city': '武汉', 'province': '湖北省'},
            {'code': 'XAN', 'name': '西安', 'city': '西安', 'province': '陕西省'},
            {'code': 'NJN', 'name': '南京', 'city': '南京', 'province': '江苏省'},
            {'code': 'HZH', 'name': '杭州', 'city': '杭州', 'province': '浙江省'},
            {'code': 'CDW', 'name': '成都', 'city': '成都', 'province': '四川省'},
            {'code': 'ZZF', 'name': '郑州', 'city': '郑州', 'province': '河南省'},
        ]
        
        station_objs = {}
        for s in stations:
            existing = Station.query.filter_by(station_code=s['code']).first()
            if not existing:
                station = Station(
                    station_code=s['code'],
                    station_name=s['name'],
                    city=s['city'],
                    province=s['province'],
                    is_active=True
                )
                db.session.add(station)
                db.session.flush()
                station_objs[s['code']] = station
                print(f"添加站点: {s['name']} ({s['code']})")
            else:
                station_objs[s['code']] = existing
                print(f"站点已存在: {s['name']} ({s['code']})")
        
        db.session.commit()
        
        trains = [
            {'number': 'G1', 'type': '高铁', 'seats': 120},
            {'number': 'G2', 'type': '高铁', 'seats': 120},
            {'number': 'G101', 'type': '高铁', 'seats': 100},
            {'number': 'G102', 'type': '高铁', 'seats': 100},
            {'number': 'D301', 'type': '动车', 'seats': 80},
            {'number': 'D302', 'type': '动车', 'seats': 80},
            {'number': 'Z1', 'type': '特快', 'seats': 150},
            {'number': 'Z2', 'type': '特快', 'seats': 150},
        ]
        
        train_objs = {}
        for t in trains:
            existing = Train.query.filter_by(train_number=t['number']).first()
            if not existing:
                train = Train(
                    train_number=t['number'],
                    train_type=t['type'],
                    total_seats=t['seats'],
                    is_active=True
                )
                db.session.add(train)
                db.session.flush()
                train_objs[t['number']] = train
                print(f"添加车次: {t['number']} ({t['type']})")
            else:
                train_objs[t['number']] = existing
                print(f"车次已存在: {t['number']} ({t['type']})")
        
        db.session.commit()
        
        schedules = [
            {
                'train': 'G1',
                'dep': 'BJP',
                'arr': 'SHH',
                'dep_time': '07:00',
                'arr_time': '11:28',
                'price': 553.0,
                'distance': 1318
            },
            {
                'train': 'G2',
                'dep': 'SHH',
                'arr': 'BJP',
                'dep_time': '08:00',
                'arr_time': '12:28',
                'price': 553.0,
                'distance': 1318
            },
            {
                'train': 'G101',
                'dep': 'BJP',
                'arr': 'NJN',
                'dep_time': '08:30',
                'arr_time': '12:15',
                'price': 402.5,
                'distance': 1023
            },
            {
                'train': 'G102',
                'dep': 'NJN',
                'arr': 'HZH',
                'dep_time': '09:00',
                'arr_time': '10:45',
                'price': 117.0,
                'distance': 284
            },
            {
                'train': 'D301',
                'dep': 'BJP',
                'arr': 'TJN',
                'dep_time': '07:30',
                'arr_time': '08:05',
                'price': 54.5,
                'distance': 120
            },
            {
                'train': 'D302',
                'dep': 'TJN',
                'arr': 'BJP',
                'dep_time': '09:00',
                'arr_time': '09:35',
                'price': 54.5,
                'distance': 120
            },
            {
                'train': 'Z1',
                'dep': 'GZG',
                'arr': 'SZQ',
                'dep_time': '08:00',
                'arr_time': '09:24',
                'price': 79.5,
                'distance': 147
            },
            {
                'train': 'Z2',
                'dep': 'SZQ',
                'arr': 'GZG',
                'dep_time': '10:00',
                'arr_time': '11:24',
                'price': 79.5,
                'distance': 147
            },
            {
                'train': 'G1',
                'dep': 'SHH',
                'arr': 'HZH',
                'dep_time': '11:40',
                'arr_time': '12:45',
                'price': 77.5,
                'distance': 169
            },
            {
                'train': 'G2',
                'dep': 'HZH',
                'arr': 'SHH',
                'dep_time': '13:00',
                'arr_time': '14:05',
                'price': 77.5,
                'distance': 169
            },
        ]
        
        schedule_objs = []
        for s in schedules:
            existing = TrainSchedule.query.join(Train).filter(
                Train.train_number == s['train'],
                TrainSchedule.departure_station_id == station_objs[s['dep']].id,
                TrainSchedule.arrival_station_id == station_objs[s['arr']].id,
                TrainSchedule.departure_time == s['dep_time']
            ).first()
            
            if not existing:
                dep_time = datetime.strptime(s['dep_time'], '%H:%M')
                arr_time = datetime.strptime(s['arr_time'], '%H:%M')
                duration = int((arr_time - dep_time).total_seconds() / 60)
                if duration < 0:
                    duration += 24 * 60
                
                schedule = TrainSchedule(
                    train_id=train_objs[s['train']].id,
                    departure_station_id=station_objs[s['dep']].id,
                    arrival_station_id=station_objs[s['arr']].id,
                    departure_time=s['dep_time'],
                    arrival_time=s['arr_time'],
                    duration_minutes=duration,
                    price=s['price'],
                    distance_km=s['distance'],
                    is_active=True
                )
                db.session.add(schedule)
                db.session.flush()
                schedule_objs.append(schedule)
                print(f"添加路线: {s['train']} {s['dep']}→{s['arr']}")
            else:
                schedule_objs.append(existing)
                print(f"路线已存在: {s['train']} {s['dep']}→{s['arr']}")
        
        db.session.commit()
        
        print("\n生成未来7天的班次...")
        today = date.today()
        for i in range(7):
            current_date = today + timedelta(days=i)
            
            for schedule in schedule_objs:
                existing = DailySchedule.query.filter_by(
                    schedule_id=schedule.id,
                    travel_date=current_date
                ).first()
                
                if not existing:
                    train = Train.query.get(schedule.train_id)
                    daily = DailySchedule(
                        schedule_id=schedule.id,
                        travel_date=current_date,
                        available_seats=train.total_seats if train else 100,
                        is_cancelled=False
                    )
                    db.session.add(daily)
                    db.session.flush()
                    
                    total_seats = train.total_seats if train else 100
                    carriages = (total_seats + 19) // 20
                    
                    seat_number = 1
                    for carriage in range(1, carriages + 1):
                        seats_in_carriage = min(20, total_seats - (carriage - 1) * 20)
                        for _ in range(seats_in_carriage):
                            seat = Seat(
                                daily_schedule_id=daily.id,
                                seat_number=f'{carriage:02d}{seat_number:02d}',
                                seat_type='普通座' if carriage <= 5 else '商务座',
                                carriage_number=carriage,
                                is_available=True
                            )
                            db.session.add(seat)
                            seat_number += 1
                    
                    print(f"  生成日期: {current_date} - 车次: {train.train_number if train else 'Unknown'}")
        
        db.session.commit()
        
        print("\n测试数据初始化完成！")
        print(f"- 站点: {len(stations)} 个")
        print(f"- 车次: {len(trains)} 个")
        print(f"- 路线: {len(schedules)} 条")
        print(f"- 日期范围: {today} 至 {today + timedelta(days=6)}")

if __name__ == '__main__':
    init_test_data()
