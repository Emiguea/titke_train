const API_BASE = '/api';
let stations = [];
let selectedSeat = null;
let selectedSchedule = null;

function getCsrfToken() {
    const name = 'csrf_token=';
    const decodedCookie = decodeURIComponent(document.cookie);
    const cookieArray = decodedCookie.split(';');
    for (let i = 0; i < cookieArray.length; i++) {
        let cookie = cookieArray[i].trim();
        if (cookie.indexOf(name) === 0) {
            return cookie.substring(name.length, cookie.length);
        }
    }
    return null;
}

function escapeHtml(text) {
    if (text === null || text === undefined) {
        return '';
    }
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function escapeJsString(str) {
    if (str === null || str === undefined) {
        return '';
    }
    return String(str)
        .replace(/\\/g, '\\\\')
        .replace(/'/g, "\\'")
        .replace(/"/g, '\\"')
        .replace(/\n/g, '\\n')
        .replace(/\r/g, '\\r')
        .replace(/\t/g, '\\t');
}

function safeNumber(num, defaultValue = 0) {
    const n = Number(num);
    return isNaN(n) ? defaultValue : n;
}

function ajaxRequest(method, url, data, callback) {
    const xhr = new XMLHttpRequest();
    xhr.open(method, API_BASE + url, true);
    xhr.setRequestHeader('Content-Type', 'application/json');
    
    const csrfToken = getCsrfToken();
    if (csrfToken) {
        xhr.setRequestHeader('X-CSRFToken', csrfToken);
    }
    
    xhr.onreadystatechange = function() {
        if (xhr.readyState === 4) {
            try {
                const response = JSON.parse(xhr.responseText);
                if (xhr.status >= 200 && xhr.status < 300) {
                    callback(null, response);
                } else {
                    if (xhr.status === 403 && response.message && response.message.includes('CSRF')) {
                        console.error('CSRF验证失败，请刷新页面重试');
                    }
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
            option1.value = escapeHtml(station.station_code);
            option1.textContent = escapeHtml(station.station_name) + ' (' + escapeHtml(station.station_code) + ')';
            departureSelect.appendChild(option1);
            
            const option2 = document.createElement('option');
            option2.value = escapeHtml(station.station_code);
            option2.textContent = escapeHtml(station.station_name) + ' (' + escapeHtml(station.station_code) + ')';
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
    
    let url = '/ticket/search?departure_station_code=' + encodeURIComponent(departureStation) + 
              '&arrival_station_code=' + encodeURIComponent(arrivalStation) + 
              '&travel_date=' + encodeURIComponent(travelDate);
    
    if (trainNumber) {
        url += '&train_number=' + encodeURIComponent(trainNumber);
    }
    if (timeStart) {
        url += '&departure_time_start=' + encodeURIComponent(timeStart);
    }
    if (timeEnd) {
        url += '&departure_time_end=' + encodeURIComponent(timeEnd);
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
    resultsList.innerHTML = '';
    
    if (!results || results.length === 0) {
        resultsList.innerHTML = `
            <div class="empty-state">
                <h3>暂无车次信息</h3>
                <p>请尝试调整查询条件</p>
            </div>
        `;
        return;
    }
    
    const fragment = document.createDocumentFragment();
    
    results.forEach(ticket => {
        const ticketItem = document.createElement('div');
        ticketItem.className = 'ticket-item';
        
        const ticketHtml = `
            <div class="ticket-header">
                <div>
                    <span class="train-number">${escapeHtml(ticket.train_number)}</span>
                    <span class="train-type">${escapeHtml(ticket.train_type || '普通')}</span>
                </div>
                <div class="price-info">
                    <div class="price">¥${safeNumber(ticket.price).toFixed(2)}</div>
                    <div class="available-seats">余票: ${safeNumber(ticket.available_seats)}张</div>
                </div>
            </div>
            <div class="ticket-body">
                <div class="departure-info">
                    <div class="departure-time">${escapeHtml(ticket.departure_time)}</div>
                    <div class="station-name">${escapeHtml(ticket.departure_station_name)}</div>
                </div>
                <div class="duration-info">
                    <div class="duration-time">${formatDuration(ticket.duration_minutes)}</div>
                    <div>-----------</div>
                </div>
                <div class="arrival-info">
                    <div class="arrival-time">${escapeHtml(ticket.arrival_time)}</div>
                    <div class="station-name">${escapeHtml(ticket.arrival_station_name)}</div>
                </div>
            </div>
            <div class="ticket-footer">
                <button class="btn btn-primary book-btn" 
                        data-daily-schedule-id="${safeNumber(ticket.daily_schedule_id)}"
                        data-train-number="${escapeHtml(ticket.train_number)}"
                        data-departure-station="${escapeHtml(ticket.departure_station_name)}"
                        data-arrival-station="${escapeHtml(ticket.arrival_station_name)}"
                        data-price="${safeNumber(ticket.price)}">
                    预订车票
                </button>
            </div>
        `;
        
        ticketItem.innerHTML = ticketHtml;
        fragment.appendChild(ticketItem);
    });
    
    resultsList.appendChild(fragment);
    
    document.querySelectorAll('.book-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const dailyScheduleId = parseInt(this.dataset.dailyScheduleId);
            const trainNumber = this.dataset.trainNumber;
            const departureStation = this.dataset.departureStation;
            const arrivalStation = this.dataset.arrivalStation;
            const price = parseFloat(this.dataset.price);
            
            openSeatSelection(dailyScheduleId, trainNumber, departureStation, arrivalStation, price);
        });
    });
}

function formatDuration(minutes) {
    if (!minutes) return '--';
    const hours = Math.floor(minutes / 60);
    const mins = minutes % 60;
    return hours + '小时' + mins + '分';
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
    
    const infoHtml = `
        <p><strong>车次:</strong> ${escapeHtml(trainNumber)}</p>
        <p><strong>行程:</strong> ${escapeHtml(fromStation)} → ${escapeHtml(toStation)}</p>
        <p><strong>票价:</strong> ¥${safeNumber(price).toFixed(2)}</p>
    `;
    
    infoDiv.innerHTML = infoHtml;
    modal.style.display = 'flex';
    
    loadAvailableSeats(dailyScheduleId);
}

function loadAvailableSeats(dailyScheduleId) {
    ajaxRequest('GET', '/ticket/daily_schedule/' + dailyScheduleId + '/available_seats', null, function(err, response) {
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
    const fragment = document.createDocumentFragment();
    const seatGrid = document.createElement('div');
    seatGrid.className = 'seat-grid';
    
    allSeats.forEach(seat => {
        const seatDiv = document.createElement('div');
        seatDiv.className = 'seat available';
        seatDiv.dataset.seatId = safeNumber(seat.id);
        seatDiv.dataset.seatNumber = escapeHtml(seat.seat_number);
        seatDiv.textContent = escapeHtml(seat.seat_number);
        
        seatDiv.addEventListener('click', function() {
            selectSeat(this);
        });
        
        seatGrid.appendChild(seatDiv);
    });
    
    fragment.appendChild(seatGrid);
    
    const btnContainer = document.createElement('p');
    btnContainer.style.textAlign = 'center';
    btnContainer.style.marginTop = '20px';
    
    const confirmBtn = document.createElement('button');
    confirmBtn.className = 'btn btn-primary';
    confirmBtn.textContent = '确认选择';
    confirmBtn.disabled = !selectedSeat;
    confirmBtn.addEventListener('click', confirmSeatSelection);
    
    btnContainer.appendChild(confirmBtn);
    fragment.appendChild(btnContainer);
    
    seatsDiv.innerHTML = '';
    seatsDiv.appendChild(fragment);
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
    
    const summaryHtml = `
        <div style="background: #f8f9fa; padding: 15px; border-radius: 5px; margin-top: 20px;">
            <h4 style="margin-bottom: 10px;">订单信息</h4>
            <p><strong>车次:</strong> ${escapeHtml(selectedSchedule.train_number)}</p>
            <p><strong>行程:</strong> ${escapeHtml(selectedSchedule.from_station)} → ${escapeHtml(selectedSchedule.to_station)}</p>
            <p><strong>座位:</strong> ${escapeHtml(selectedSeat.number)}</p>
            <p><strong>票价:</strong> ¥${safeNumber(selectedSchedule.price).toFixed(2)}</p>
        </div>
    `;
    
    summaryDiv.innerHTML = summaryHtml;
    modal.style.display = 'flex';
}

function submitOrder() {
    const name = document.getElementById('passenger_name').value.trim();
    const idCard = document.getElementById('passenger_id_card').value.trim();
    const phone = document.getElementById('passenger_phone').value.trim();
    
    if (!name || !idCard) {
        showToast('请填写乘客姓名和身份证号', 'error');
        return;
    }
    
    if (idCard.length !== 18) {
        showToast('身份证号必须为18位', 'error');
        return;
    }
    
    const idCardRegex = /^[1-9]\d{5}(18|19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{3}[\dXx]$/;
    if (!idCardRegex.test(idCard)) {
        showToast('身份证号格式不正确', 'error');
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
    
    const infoHtml = `
        <div style="text-align: center; padding: 20px;">
            <h3>订单号: ${escapeHtml(orderData.order_number)}</h3>
            <p style="font-size: 36px; color: #e74c3c; margin: 20px 0;">
                ¥${safeNumber(orderData.total_amount).toFixed(2)}
            </p>
            <p><strong>乘客:</strong> ${escapeHtml(orderData.passenger_name)}</p>
            <p><strong>座位:</strong> ${escapeHtml(orderData.seat_number || '-')}</p>
            <p style="color: #999; margin-top: 20px;">请在15分钟内完成支付</p>
        </div>
    `;
    
    infoDiv.innerHTML = infoHtml;
    
    const orderNumberDiv = document.createElement('div');
    orderNumberDiv.id = 'payment-order-number';
    orderNumberDiv.style.display = 'none';
    orderNumberDiv.textContent = escapeHtml(orderData.order_number);
    infoDiv.appendChild(orderNumberDiv);
    
    modal.style.display = 'flex';
}

function simulatePayment() {
    const orderNumberDiv = document.getElementById('payment-order-number');
    const orderNumber = orderNumberDiv.textContent;
    
    ajaxRequest('POST', '/booking/order/' + encodeURIComponent(orderNumber) + '/pay', null, function(err, response) {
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
    const orderNumber = document.getElementById('order_number').value.trim();
    const idCard = document.getElementById('order_id_card').value.trim();
    
    let url = '/booking/orders';
    let params = [];
    
    if (orderNumber) {
        params.push('order_number=' + encodeURIComponent(orderNumber));
    }
    if (idCard) {
        params.push('passenger_id_card=' + encodeURIComponent(idCard));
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
    orderList.innerHTML = '';
    
    if (!orders || orders.length === 0) {
        orderList.innerHTML = `
            <div class="empty-state">
                <h3>暂无订单</h3>
                <p>请输入订单号或身份证号查询</p>
            </div>
        `;
        return;
    }
    
    const fragment = document.createDocumentFragment();
    
    orders.forEach(order => {
        const scheduleInfo = order.schedule_info || {};
        const statusClass = getStatusClass(order.status);
        
        const orderItem = document.createElement('div');
        orderItem.className = 'order-item';
        
        let actionsHtml = '';
        if (order.status === '待支付') {
            actionsHtml = `
                <button class="btn btn-primary pay-order-btn" data-order-number="${escapeHtml(order.order_number)}">立即支付</button>
                <button class="btn btn-danger cancel-order-btn" data-order-number="${escapeHtml(order.order_number)}">取消订单</button>
            `;
        } else if (order.status === '已支付') {
            actionsHtml = `
                <button class="btn btn-warning refund-order-btn" data-order-number="${escapeHtml(order.order_number)}">申请退款</button>
            `;
        }
        
        const orderHtml = `
            <div class="order-header">
                <div>
                    <span class="order-number">订单号: ${escapeHtml(order.order_number)}</span>
                </div>
                <span class="status-badge ${statusClass}">${escapeHtml(order.status)}</span>
            </div>
            <div class="order-body">
                <div class="order-info">
                    <label>车次</label>
                    <p>${escapeHtml(scheduleInfo.train_number || '-')}</p>
                </div>
                <div class="order-info">
                    <label>行程</label>
                    <p>${escapeHtml(scheduleInfo.departure_station_name || '-')} → ${escapeHtml(scheduleInfo.arrival_station_name || '-')}</p>
                </div>
                <div class="order-info">
                    <label>日期</label>
                    <p>${escapeHtml(order.travel_date || '-')}</p>
                </div>
                <div class="order-info">
                    <label>乘客</label>
                    <p>${escapeHtml(order.passenger_name)}</p>
                </div>
                <div class="order-info">
                    <label>座位</label>
                    <p>${escapeHtml(order.seat_number || '-')}</p>
                </div>
                <div class="order-info">
                    <label>金额</label>
                    <p style="color: #e74c3c;">¥${safeNumber(order.total_amount).toFixed(2)}</p>
                </div>
            </div>
            <div class="order-actions">
                ${actionsHtml}
            </div>
        `;
        
        orderItem.innerHTML = orderHtml;
        fragment.appendChild(orderItem);
    });
    
    orderList.appendChild(fragment);
    
    document.querySelectorAll('.pay-order-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            payOrder(this.dataset.orderNumber);
        });
    });
    
    document.querySelectorAll('.cancel-order-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            cancelOrder(this.dataset.orderNumber);
        });
    });
    
    document.querySelectorAll('.refund-order-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            refundOrder(this.dataset.orderNumber);
        });
    });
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
    ajaxRequest('POST', '/booking/order/' + encodeURIComponent(orderNumber) + '/pay', null, function(err, response) {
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
    
    ajaxRequest('POST', '/booking/order/' + encodeURIComponent(orderNumber) + '/cancel', null, function(err, response) {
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
    
    ajaxRequest('POST', '/booking/order/' + encodeURIComponent(orderNumber) + '/refund', null, function(err, response) {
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
    
    ajaxRequest('GET', '/ticket/train/' + encodeURIComponent(trainNumber) + '/timetable', null, function(err, response) {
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
    timetableList.innerHTML = '';
    
    if (!data || !data.timetable || data.timetable.length === 0) {
        timetableList.innerHTML = `
            <div class="empty-state">
                <h3>暂无时刻表信息</h3>
                <p>请检查车次号是否正确</p>
            </div>
        `;
        return;
    }
    
    const container = document.createElement('div');
    
    const infoP = document.createElement('p');
    infoP.style.marginBottom = '15px';
    infoP.innerHTML = '<strong>车次:</strong> ' + escapeHtml(data.train_number) + ' | <strong>类型:</strong> ' + escapeHtml(data.train_type);
    container.appendChild(infoP);
    
    const table = document.createElement('table');
    table.className = 'data-table';
    
    const thead = document.createElement('thead');
    thead.innerHTML = `
        <tr>
            <th>序号</th>
            <th>站点</th>
            <th>到达时间</th>
            <th>出发时间</th>
            <th>停留</th>
        </tr>
    `;
    table.appendChild(thead);
    
    const tbody = document.createElement('tbody');
    
    data.timetable.forEach((station, index) => {
        const tr = document.createElement('tr');
        
        const stationText = escapeHtml(station.station) + ' (' + escapeHtml(station.station_code) + ')';
        const arrivalTime = escapeHtml(station.arrival_time || '起点');
        const departureTime = escapeHtml(station.departure_time || '终点');
        const durationText = station.duration ? safeNumber(station.duration) + '分钟' : '-';
        
        tr.innerHTML = `
            <td>${index + 1}</td>
            <td>${stationText}</td>
            <td>${arrivalTime}</td>
            <td>${departureTime}</td>
            <td>${durationText}</td>
        `;
        
        tbody.appendChild(tr);
    });
    
    table.appendChild(tbody);
    container.appendChild(table);
    timetableList.appendChild(container);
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
