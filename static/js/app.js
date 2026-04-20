const API_BASE = '/api';
let stations = [];
let selectedSeat = null;
let selectedSchedule = null;

function ajaxRequest(method, url, data, callback) {
    const xhr = new XMLHttpRequest();
    xhr.open(method, API_BASE + url, true);
    xhr.setRequestHeader('Content-Type', 'application/json');
    
    xhr.onreadystatechange = function() {
        if (xhr.readyState === 4) {
            try {
                const response = JSON.parse(xhr.responseText);
                if (xhr.status >= 200 && xhr.status < 300) {
                    callback(null, response);
                } else {
                    callback(new Error(response.message || '请求失败'), response);
                }
            } catch (e) {
                callback(new Error('解析响应失败'), null);
            }
        }
    };
    
    xhr.onerror = function() {
        callback(new Error('网络错误'), null);
    };
    
    if (data) {
        xhr.send(JSON.stringify(data));
    } else {
        xhr.send();
    }
}

function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = 'toast ' + type + ' show';
    
    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

function showSection(sectionName) {
    document.querySelectorAll('.nav-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    event.target.classList.add('active');
    
    document.querySelectorAll('.section').forEach(section => {
        section.style.display = 'none';
    });
    document.getElementById(sectionName + '-section').style.display = 'block';
}

function loadStations() {
    ajaxRequest('GET', '/ticket/stations', null, function(err, response) {
        if (err) {
            showToast('加载站点列表失败: ' + err.message, 'error');
            return;
        }
        
        stations = response.data || [];
        
        const departureSelect = document.getElementById('departure_station');
        const arrivalSelect = document.getElementById('arrival_station');
        
        departureSelect.innerHTML = '<option value="">请选择出发站</option>';
        arrivalSelect.innerHTML = '<option value="">请选择到达站</option>';
        
        stations.forEach(station => {
            const option1 = document.createElement('option');
            option1.value = station.station_code;
            option1.textContent = `${station.station_name} (${station.station_code})`;
            departureSelect.appendChild(option1);
            
            const option2 = document.createElement('option');
            option2.value = station.station_code;
            option2.textContent = `${station.station_name} (${station.station_code})`;
            arrivalSelect.appendChild(option2);
        });
    });
}

document.getElementById('search-form').addEventListener('submit', function(e) {
    e.preventDefault();
    
    const departureStation = document.getElementById('departure_station').value;
    const arrivalStation = document.getElementById('arrival_station').value;
    const travelDate = document.getElementById('travel_date').value;
    const trainNumber = document.getElementById('train_number').value;
    const timeStart = document.getElementById('departure_time_start').value;
    const timeEnd = document.getElementById('departure_time_end').value;
    
    let url = `/ticket/search?departure_station_code=${departureStation}&arrival_station_code=${arrivalStation}&travel_date=${travelDate}`;
    
    if (trainNumber) {
        url += `&train_number=${encodeURIComponent(trainNumber)}`;
    }
    if (timeStart) {
        url += `&departure_time_start=${timeStart}`;
    }
    if (timeEnd) {
        url += `&departure_time_end=${timeEnd}`;
    }
    
    ajaxRequest('GET', url, null, function(err, response) {
        if (err) {
            showToast('查询失败: ' + err.message, 'error');
            return;
        }
        
        displaySearchResults(response.data || [], travelDate);
    });
});

function displaySearchResults(results, travelDate) {
    const resultsSection = document.getElementById('search-results');
    const resultsList = document.getElementById('results-list');
    
    resultsSection.style.display = 'block';
    
    if (!results || results.length === 0) {
        resultsList.innerHTML = `
            <div class="empty-state">
                <h3>暂无车次信息</h3>
                <p>请尝试调整查询条件</p>
            </div>
        `;
        return;
    }
    
    let html = '';
    results.forEach(ticket => {
        html += `
            <div class="ticket-item">
                <div class="ticket-header">
                    <div>
                        <span class="train-number">${ticket.train_number}</span>
                        <span class="train-type">${ticket.train_type || '普通'}</span>
                    </div>
                    <div class="price-info">
                        <div class="price">¥${ticket.price.toFixed(2)}</div>
                        <div class="available-seats">余票: ${ticket.available_seats}张</div>
                    </div>
                </div>
                <div class="ticket-body">
                    <div class="departure-info">
                        <div class="departure-time">${ticket.departure_time}</div>
                        <div class="station-name">${ticket.departure_station_name}</div>
                    </div>
                    <div class="duration-info">
                        <div class="duration-time">${formatDuration(ticket.duration_minutes)}</div>
                        <div>-----------</div>
                    </div>
                    <div class="arrival-info">
                        <div class="arrival-time">${ticket.arrival_time}</div>
                        <div class="station-name">${ticket.arrival_station_name}</div>
                    </div>
                </div>
                <div class="ticket-footer">
                    <button class="btn btn-primary" onclick="openSeatSelection(${ticket.daily_schedule_id}, '${ticket.train_number}', '${ticket.departure_station_name}', '${ticket.arrival_station_name}', ${ticket.price})">
                        预订车票
                    </button>
                </div>
            </div>
        `;
    });
    
    resultsList.innerHTML = html;
}

function formatDuration(minutes) {
    if (!minutes) return '--';
    const hours = Math.floor(minutes / 60);
    const mins = minutes % 60;
    return `${hours}小时${mins}分`;
}

function openSeatSelection(dailyScheduleId, trainNumber, fromStation, toStation, price) {
    selectedSchedule = {
        daily_schedule_id: dailyScheduleId,
        train_number: trainNumber,
        from_station: fromStation,
        to_station: toStation,
        price: price
    };
    selectedSeat = null;
    
    const modal = document.getElementById('seat-selection-modal');
    const infoDiv = document.getElementById('seat-selection-info');
    
    infoDiv.innerHTML = `
        <p><strong>车次:</strong> ${trainNumber}</p>
        <p><strong>行程:</strong> ${fromStation} → ${toStation}</p>
        <p><strong>票价:</strong> ¥${price.toFixed(2)}</p>
    `;
    
    modal.style.display = 'flex';
    
    loadAvailableSeats(dailyScheduleId);
}

function loadAvailableSeats(dailyScheduleId) {
    ajaxRequest('GET', `/ticket/daily_schedule/${dailyScheduleId}/available_seats`, null, function(err, response) {
        if (err) {
            showToast('加载座位信息失败: ' + err.message, 'error');
            closeSeatModal();
            return;
        }
        
        displaySeats(response.data);
    });
}

function displaySeats(data) {
    const seatsDiv = document.getElementById('available-seats');
    
    if (!data || !data.all_available_seats || data.all_available_seats.length === 0) {
        seatsDiv.innerHTML = `
            <div class="empty-state">
                <h3>暂无可用座位</h3>
                <p>该车次座位已售罄</p>
            </div>
        `;
        return;
    }
    
    const allSeats = data.all_available_seats;
    
    let html = '<div class="seat-grid">';
    
    allSeats.forEach(seat => {
        const carriage = seat.carriage_number;
        const seatNum = seat.seat_number;
        html += `
            <div class="seat available" 
                 data-seat-id="${seat.id}" 
                 data-seat-number="${seatNum}" 
                 onclick="selectSeat(this)">
                ${seatNum}
            </div>
        `;
    });
    
    html += '</div>';
    html += `
        <p style="text-align: center; margin-top: 20px;">
            <button class="btn btn-primary" onclick="confirmSeatSelection()" ${!selectedSeat ? 'disabled' : ''}>
                确认选择
            </button>
        </p>
    `;
    
    seatsDiv.innerHTML = html;
}

function selectSeat(element) {
    document.querySelectorAll('.seat.selected').forEach(seat => {
        seat.classList.remove('selected');
    });
    
    element.classList.add('selected');
    
    selectedSeat = {
        id: parseInt(element.dataset.seatId),
        number: element.dataset.seatNumber
    };
    
    const btn = document.querySelector('#available-seats .btn-primary');
    if (btn) btn.disabled = false;
}

function confirmSeatSelection() {
    if (!selectedSeat) {
        showToast('请先选择座位', 'info');
        return;
    }
    
    closeSeatModal();
    showOrderConfirmModal();
}

function showOrderConfirmModal() {
    const modal = document.getElementById('order-confirm-modal');
    const summaryDiv = document.getElementById('order-summary');
    
    summaryDiv.innerHTML = `
        <div style="background: #f8f9fa; padding: 15px; border-radius: 5px; margin-top: 20px;">
            <h4 style="margin-bottom: 10px;">订单信息</h4>
            <p><strong>车次:</strong> ${selectedSchedule.train_number}</p>
            <p><strong>行程:</strong> ${selectedSchedule.from_station} → ${selectedSchedule.to_station}</p>
            <p><strong>座位:</strong> ${selectedSeat.number}</p>
            <p><strong>票价:</strong> ¥${selectedSchedule.price.toFixed(2)}</p>
        </div>
    `;
    
    modal.style.display = 'flex';
}

function submitOrder() {
    const name = document.getElementById('passenger_name').value;
    const idCard = document.getElementById('passenger_id_card').value;
    const phone = document.getElementById('passenger_phone').value;
    
    if (!name || !idCard) {
        showToast('请填写乘客姓名和身份证号', 'error');
        return;
    }
    
    if (idCard.length !== 18) {
        showToast('身份证号必须为18位', 'error');
        return;
    }
    
    const data = {
        daily_schedule_id: selectedSchedule.daily_schedule_id,
        seat_id: selectedSeat.id,
        passenger_name: name,
        passenger_id_card: idCard,
        passenger_phone: phone
    };
    
    ajaxRequest('POST', '/booking/select_seat', data, function(err, response) {
        if (err) {
            showToast('订单创建失败: ' + err.message, 'error');
            return;
        }
        
        closeOrderConfirmModal();
        showPaymentModal(response.data);
    });
}

function showPaymentModal(orderData) {
    const modal = document.getElementById('payment-modal');
    const infoDiv = document.getElementById('payment-info');
    
    infoDiv.innerHTML = `
        <div style="text-align: center; padding: 20px;">
            <h3>订单号: ${orderData.order_number}</h3>
            <p style="font-size: 36px; color: #e74c3c; margin: 20px 0;">
                ¥${orderData.total_amount.toFixed(2)}
            </p>
            <p><strong>乘客:</strong> ${orderData.passenger_name}</p>
            <p><strong>座位:</strong> ${orderData.seat_number}</p>
            <p style="color: #999; margin-top: 20px;">请在15分钟内完成支付</p>
            <div id="payment-order-number" style="display:none;">${orderData.order_number}</div>
        </div>
    `;
    
    modal.style.display = 'flex';
}

function simulatePayment() {
    const orderNumberDiv = document.getElementById('payment-order-number');
    const orderNumber = orderNumberDiv.textContent;
    
    ajaxRequest('POST', `/booking/order/${orderNumber}/pay`, null, function(err, response) {
        if (err) {
            showToast('支付失败: ' + err.message, 'error');
            return;
        }
        
        showToast('支付成功！', 'success');
        closePaymentModal();
        
        setTimeout(() => {
            document.getElementById('order_id_card').value = response.data.passenger_id_card;
            showSection('booking');
            searchOrders();
        }, 1000);
    });
}

document.getElementById('order-search-form').addEventListener('submit', function(e) {
    e.preventDefault();
    searchOrders();
});

function searchOrders() {
    const orderNumber = document.getElementById('order_number').value;
    const idCard = document.getElementById('order_id_card').value;
    
    let url = '/booking/orders';
    let params = [];
    
    if (orderNumber) {
        params.push(`order_number=${encodeURIComponent(orderNumber)}`);
    }
    if (idCard) {
        params.push(`passenger_id_card=${encodeURIComponent(idCard)}`);
    }
    
    if (params.length > 0) {
        url += '?' + params.join('&');
    }
    
    ajaxRequest('GET', url, null, function(err, response) {
        if (err) {
            showToast('查询订单失败: ' + err.message, 'error');
            return;
        }
        
        displayOrders(response.data || []);
    });
}

function displayOrders(orders) {
    const resultsSection = document.getElementById('order-results');
    const orderList = document.getElementById('order-list');
    
    resultsSection.style.display = 'block';
    
    if (!orders || orders.length === 0) {
        orderList.innerHTML = `
            <div class="empty-state">
                <h3>暂无订单</h3>
                <p>请输入订单号或身份证号查询</p>
            </div>
        `;
        return;
    }
    
    let html = '';
    orders.forEach(order => {
        const scheduleInfo = order.schedule_info || {};
        const statusClass = getStatusClass(order.status);
        
        html += `
            <div class="order-item">
                <div class="order-header">
                    <div>
                        <span class="order-number">订单号: ${order.order_number}</span>
                    </div>
                    <span class="status-badge ${statusClass}">${order.status}</span>
                </div>
                <div class="order-body">
                    <div class="order-info">
                        <label>车次</label>
                        <p>${scheduleInfo.train_number || '-'}</p>
                    </div>
                    <div class="order-info">
                        <label>行程</label>
                        <p>${scheduleInfo.departure_station_name || '-'} → ${scheduleInfo.arrival_station_name || '-'}</p>
                    </div>
                    <div class="order-info">
                        <label>日期</label>
                        <p>${order.travel_date || '-'}</p>
                    </div>
                    <div class="order-info">
                        <label>乘客</label>
                        <p>${order.passenger_name}</p>
                    </div>
                    <div class="order-info">
                        <label>座位</label>
                        <p>${order.seat_number || '-'}</p>
                    </div>
                    <div class="order-info">
                        <label>金额</label>
                        <p style="color: #e74c3c;">¥${order.total_amount.toFixed(2)}</p>
                    </div>
                </div>
                <div class="order-actions">
                    ${order.status === '待支付' ? `
                        <button class="btn btn-primary" onclick="payOrder('${order.order_number}')">立即支付</button>
                        <button class="btn btn-danger" onclick="cancelOrder('${order.order_number}')">取消订单</button>
                    ` : ''}
                    ${order.status === '已支付' ? `
                        <button class="btn btn-warning" onclick="refundOrder('${order.order_number}')">申请退款</button>
                    ` : ''}
                </div>
            </div>
        `;
    });
    
    orderList.innerHTML = html;
}

function getStatusClass(status) {
    switch(status) {
        case '已支付':
        case '已完成':
            return 'status-paid';
        case '待支付':
            return 'status-pending';
        case '已取消':
        case '已退款':
            return 'status-cancelled';
        default:
            return 'status-pending';
    }
}

function payOrder(orderNumber) {
    ajaxRequest('POST', `/booking/order/${orderNumber}/pay`, null, function(err, response) {
        if (err) {
            showToast('支付失败: ' + err.message, 'error');
            return;
        }
        
        showToast('支付成功！', 'success');
        searchOrders();
    });
}

function cancelOrder(orderNumber) {
    if (!confirm('确定要取消该订单吗？')) return;
    
    ajaxRequest('POST', `/booking/order/${orderNumber}/cancel`, null, function(err, response) {
        if (err) {
            showToast('取消失败: ' + err.message, 'error');
            return;
        }
        
        showToast('订单已取消', 'success');
        searchOrders();
    });
}

function refundOrder(orderNumber) {
    if (!confirm('确定要申请退款吗？')) return;
    
    ajaxRequest('POST', `/booking/order/${orderNumber}/refund`, null, function(err, response) {
        if (err) {
            showToast('退款失败: ' + err.message, 'error');
            return;
        }
        
        showToast('退款成功！', 'success');
        searchOrders();
    });
}

document.getElementById('timetable-form').addEventListener('submit', function(e) {
    e.preventDefault();
    
    const trainNumber = document.getElementById('timetable_train_number').value.trim();
    
    if (!trainNumber) {
        showToast('请输入车次号', 'error');
        return;
    }
    
    ajaxRequest('GET', `/ticket/train/${encodeURIComponent(trainNumber)}/timetable`, null, function(err, response) {
        if (err) {
            showToast('查询失败: ' + err.message, 'error');
            return;
        }
        
        displayTimetable(response.data);
    });
});

function displayTimetable(data) {
    const resultsSection = document.getElementById('timetable-results');
    const timetableList = document.getElementById('timetable-list');
    
    resultsSection.style.display = 'block';
    
    if (!data || !data.timetable || data.timetable.length === 0) {
        timetableList.innerHTML = `
            <div class="empty-state">
                <h3>暂无时刻表信息</h3>
                <p>请检查车次号是否正确</p>
            </div>
        `;
        return;
    }
    
    let html = `
        <p style="margin-bottom: 15px;"><strong>车次:</strong> ${data.train_number} | <strong>类型:</strong> ${data.train_type}</p>
        <table class="data-table">
            <thead>
                <tr>
                    <th>序号</th>
                    <th>站点</th>
                    <th>到达时间</th>
                    <th>出发时间</th>
                    <th>停留</th>
                </tr>
            </thead>
            <tbody>
    `;
    
    data.timetable.forEach((station, index) => {
        html += `
            <tr>
                <td>${index + 1}</td>
                <td>${station.station} (${station.station_code})</td>
                <td>${station.arrival_time || '起点'}</td>
                <td>${station.departure_time || '终点'}</td>
                <td>${station.duration ? station.duration + '分钟' : '-'}</td>
            </tr>
        `;
    });
    
    html += '</tbody></table>';
    timetableList.innerHTML = html;
}

function closeSeatModal() {
    document.getElementById('seat-selection-modal').style.display = 'none';
}

function closeOrderConfirmModal() {
    document.getElementById('order-confirm-modal').style.display = 'none';
    document.getElementById('order-form').reset();
}

function closePaymentModal() {
    document.getElementById('payment-modal').style.display = 'none';
}

document.querySelectorAll('.modal').forEach(modal => {
    modal.addEventListener('click', function(e) {
        if (e.target === this) {
            this.style.display = 'none';
        }
    });
});

document.addEventListener('DOMContentLoaded', function() {
    loadStations();
    
    const today = new Date();
    const dateStr = today.toISOString().split('T')[0];
    document.getElementById('travel_date').value = dateStr;
    document.getElementById('travel_date').min = dateStr;
});
