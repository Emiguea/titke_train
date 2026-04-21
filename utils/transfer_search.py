from datetime import datetime, timedelta
from collections import defaultdict, deque
from models import db, Station, TrainSchedule, DailySchedule, Seat

MIN_TRANSFER_MINUTES = 30
MAX_TRANSFER_COUNT = 2

def time_to_minutes(time_str):
    if not time_str:
        return 0
    try:
        h, m = map(int, time_str.split(':'))
        return h * 60 + m
    except (ValueError, AttributeError):
        return 0

def minutes_to_time(minutes):
    minutes = minutes % 1440
    h = minutes // 60
    m = minutes % 60
    return f'{h:02d}:{m:02d}'

def build_station_graph(travel_date):
    schedules = db.session.query(
        TrainSchedule, DailySchedule
    ).join(
        DailySchedule, TrainSchedule.id == DailySchedule.schedule_id
    ).filter(
        TrainSchedule.is_active == True,
        DailySchedule.travel_date == travel_date,
        DailySchedule.is_cancelled == False
    ).all()
    
    graph = defaultdict(list)
    
    for schedule, daily_schedule in schedules:
        dep_station_id = schedule.departure_station_id
        arr_station_id = schedule.arrival_station_id
        
        if dep_station_id == arr_station_id:
            continue
        
        edge = {
            'schedule_id': schedule.id,
            'daily_schedule_id': daily_schedule.id,
            'train_id': schedule.train_id,
            'train_number': schedule.train.train_number if schedule.train else None,
            'train_type': schedule.train.train_type if schedule.train else None,
            'departure_station_id': dep_station_id,
            'arrival_station_id': arr_station_id,
            'departure_time': schedule.departure_time,
            'arrival_time': schedule.arrival_time,
            'departure_minutes': time_to_minutes(schedule.departure_time),
            'arrival_minutes': time_to_minutes(schedule.arrival_time),
            'duration_minutes': schedule.duration_minutes,
            'price': schedule.price,
            'distance_km': schedule.distance_km,
            'available_seats': daily_schedule.available_seats
        }
        
        graph[dep_station_id].append(edge)
    
    return graph

def find_transfer_paths(graph, departure_station_id, arrival_station_id, 
                        earliest_departure=None, max_transfers=MAX_TRANSFER_COUNT):
    if departure_station_id == arrival_station_id:
        return []
    
    all_paths = []
    
    queue = deque()
    queue.append({
        'current_station': departure_station_id,
        'path': [],
        'arrival_time': time_to_minutes(earliest_departure) if earliest_departure else 0,
        'transfer_count': 0
    })
    
    visited = set()
    
    while queue:
        state = queue.popleft()
        current_station = state['current_station']
        current_path = state['path']
        last_arrival_time = state['arrival_time']
        transfer_count = state['transfer_count']
        
        if current_station == arrival_station_id and current_path:
            total_duration = 0
            total_price = 0
            first_departure = None
            last_arrival = None
            
            for leg in current_path:
                total_price += leg['price']
                if first_departure is None:
                    first_departure = leg['departure_minutes']
                last_arrival = leg['arrival_minutes']
            
            if last_arrival < first_departure:
                last_arrival += 1440
            
            total_duration = last_arrival - first_departure
            
            path_info = {
                'legs': current_path,
                'transfer_count': len(current_path) - 1,
                'total_duration_minutes': total_duration,
                'total_price': round(total_price, 2),
                'first_departure_time': current_path[0]['departure_time'] if current_path else None,
                'last_arrival_time': current_path[-1]['arrival_time'] if current_path else None
            }
            all_paths.append(path_info)
            continue
        
        if transfer_count > max_transfers:
            continue
        
        if current_station not in graph:
            continue
        
        for edge in graph[current_station]:
            dep_time = edge['departure_minutes']
            arr_time = edge['arrival_minutes']
            
            if current_path:
                if dep_time < last_arrival_time + MIN_TRANSFER_MINUTES:
                    if dep_time + 1440 < last_arrival_time + MIN_TRANSFER_MINUTES:
                        continue
            
            next_state = {
                'current_station': edge['arrival_station_id'],
                'path': current_path + [edge],
                'arrival_time': arr_time if arr_time >= dep_time else arr_time + 1440,
                'transfer_count': transfer_count + 1 if current_path else 0
            }
            
            queue.append(next_state)
    
    if not all_paths:
        return []
    
    all_paths.sort(key=lambda x: (
        x['transfer_count'],
        x['total_duration_minutes'],
        x['total_price']
    ))
    
    seen = set()
    unique_paths = []
    for path in all_paths:
        key = tuple((leg['train_number'], leg['departure_station_id'], leg['arrival_station_id']) 
                    for leg in path['legs'])
        if key not in seen:
            seen.add(key)
            unique_paths.append(path)
    
    return unique_paths[:10]

def get_station_by_code(code):
    return Station.query.filter_by(station_code=code.upper(), is_active=True).first()

def get_station_by_id(station_id):
    return Station.query.get(station_id)

def enrich_transfer_path(path, travel_date):
    enriched_legs = []
    
    for leg in path['legs']:
        dep_station = get_station_by_id(leg['departure_station_id'])
        arr_station = get_station_by_id(leg['arrival_station_id'])
        
        enriched_leg = {
            **leg,
            'departure_station_name': dep_station.station_name if dep_station else None,
            'departure_station_code': dep_station.station_code if dep_station else None,
            'arrival_station_name': arr_station.station_name if arr_station else None,
            'arrival_station_code': arr_station.station_code if arr_station else None,
            'travel_date': travel_date.isoformat() if travel_date else None
        }
        enriched_legs.append(enriched_leg)
    
    path['legs'] = enriched_legs
    
    if len(enriched_legs) > 1:
        transfers = []
        for i in range(len(enriched_legs) - 1):
            prev_leg = enriched_legs[i]
            next_leg = enriched_legs[i + 1]
            
            prev_arr_time = prev_leg['arrival_minutes']
            next_dep_time = next_leg['departure_minutes']
            
            if next_dep_time < prev_arr_time:
                next_dep_time += 1440
            
            transfer_minutes = next_dep_time - prev_arr_time
            
            transfers.append({
                'transfer_station_name': prev_leg['arrival_station_name'],
                'transfer_station_code': prev_leg['arrival_station_code'],
                'transfer_minutes': transfer_minutes,
                'prev_arrival_time': prev_leg['arrival_time'],
                'next_departure_time': next_leg['departure_time']
            })
        
        path['transfers'] = transfers
    else:
        path['transfers'] = []
    
    return path

def search_transfer_tickets(departure_station_code, arrival_station_code, 
                              travel_date, max_transfers=MAX_TRANSFER_COUNT,
                              earliest_departure=None):
    dep_station = get_station_by_code(departure_station_code)
    arr_station = get_station_by_code(arrival_station_code)
    
    if not dep_station or not arr_station:
        return []
    
    if dep_station.id == arr_station.id:
        return []
    
    graph = build_station_graph(travel_date)
    
    paths = find_transfer_paths(
        graph,
        dep_station.id,
        arr_station.id,
        earliest_departure=earliest_departure,
        max_transfers=max_transfers
    )
    
    enriched_paths = []
    for path in paths:
        enriched = enrich_transfer_path(path, travel_date)
        enriched_paths.append(enriched)
    
    return enriched_paths
