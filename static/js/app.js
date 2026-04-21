const API_BASE = '/api';
let stations = [];
let selectedSeat = null;
let selectedSchedule = null;
let currentSearchMode = 'direct';
let selectedTransferRoute = null;
let transferSelectedSeats = {};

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

document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', function() {
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        this.classList.add('active');
        
        currentSearchMode = this.dataset.tab;
        
        const transferOptions = document.getElementById('transfer-options');
        if (currentSearchMode === 'transfer') {
            transferOptions.style.display = 'block';
        } else {
            transferOptions.style.display = 'none';
        }
    });
});

document.getElementById('search-form').addEventListener('submit', function(e) {
    e.preventDefault();
    
    const departureStation = document.getElementById('departure_station').value;
    const arrivalStation = document.getElementById('arrival_station').value;
    const travelDate = document.getElementById('travel_date').value;
    
    if (currentSearchMode === 'direct') {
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
    } else {
        const maxTransfers = document.getElementById('max_transfers').value;
        
        if (maxTransfers === '0') {
            switchToDirectAndSearch(departureStation, arrivalStation, travelDate);
            return;
        }
        
        const earliestDeparture = document.getElementById('earliest_departure').value;
        
        let url = '/ticket/transfer/search?departure_station_code=' + encodeURIComponent(departureStation) + 
                  '&arrival_station_code=' + encodeURIComponent(arrivalStation) + 
                  '&travel_date=' + encodeURIComponent(travelDate) +
                  '&max_transfers=' + encodeURIComponent(maxTransfers);
        
        if (earliestDeparture) {
            url += '&earliest_departure=' + encodeURIComponent(earliestDeparture);
        }
        
        ajaxRequest('GET', url, null, function(err, response) {
            if (err) {
                showToast('查询中转票失败: ' + err.message, 'error');
                return;
            }
            
            displayTransferResults(response.data || []);
        });
    }
});

function switchToDirectAndSearch(departureStation, arrivalStation, travelDate) {
    showToast('已切换到直达票查询', 'info');
    
    document.querySelectorAll('.tab-btn').forEach(btn => {
        if (btn.dataset.tab === 'direct') {
            btn.classList.add('active');
        } else {
            btn.classList.remove('active');
        }
    });
    
    currentSearchMode = 'direct';
    
    const transferOptions = document.getElementById('transfer-options');
    transferOptions.style.display = 'none';
    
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
}

function displayTransferResults(data) {
    const resultsSection = document.getElementById('search-results');
    const resultsList = document.getElementById('results-list');
    const resultsSummary = document.getElementById('results-summary');
    
    resultsSection.style.display = 'block';
    resultsList.innerHTML = '';
    
    if (!data || !data.routes || data.routes.length === 0) {
        resultsSummary.style.display = 'none';
        resultsList.innerHTML = `
            <div class="empty-state">
                <h3>暂无车次信息</h3>
                <p>请尝试调整查询条件</p>
            </div>
        `;
        return;
    }
    
    if (data.direct_count !== undefined || data.transfer_count !== undefined) {
        resultsSummary.style.display = 'block';
        resultsSummary.innerHTML = `
            <div class="route-summary">
                <div class="route-summary-item">
                    <span class="route-summary-label">出发站：</span>
                    <span class="route-summary-value">${escapeHtml(data.departure_station ? data.departure_station.name : '-')}</span>
                </div>
                <div class="route-summary-item">
                    <span class="route-summary-label">到达站：</span>
                    <span class="route-summary-value">${escapeHtml(data.arrival_station ? data.arrival_station.name : '-')}</span>
                </div>
                <div class="route-summary-item">
                    <span class="route-summary-label">直达：</span>
                    <span class="route-summary-value">${safeNumber(data.direct_count)} 个</span>
                </div>
                <div class="route-summary-item">
                    <span class="route-summary-label">中转：</span>
                    <span class="route-summary-value">${safeNumber(data.transfer_count)} 个</span>
                </div>
                <div class="route-summary-item">
                    <span class="route-summary-label">总共：</span>
                    <span class="route-summary-value">${safeNumber(data.total_count)} 个方案</span>
                </div>
            </div>
        `;
    } else {
        resultsSummary.style.display = 'none';
    }
    
    const fragment = document.createDocumentFragment();
    
    data.routes.forEach((route, index) => {
        const routeItem = document.createElement('div');
        routeItem.className = 'transfer-route-item';
        
        const isDirect = route.is_direct || (route.transfer_count === 0);
        const badgeClass = isDirect ? 'transfer-direct-badge' : 'transfer-badge';
        const badgeText = isDirect ? '直达' : (route.transfer_count === 1 ? '1次换乘' : route.transfer_count + '次换乘');
        
        let legsHtml = '';
        route.legs.forEach((leg, legIndex) => {
            legsHtml += `
                <div class="transfer-leg">
                    <div>
                        <div class="leg-train-number">${escapeHtml(leg.train_number || '-')}</div>
                        <div style="display: flex; align-items: center; gap: 10px;">
                            <div>
                                <div class="leg-time">${escapeHtml(leg.departure_time)}</div>
                                <div class="leg-station">${escapeHtml(leg.departure_station_name || '-')}</div>
                            </div>
                            <div class="transfer-station-arrow">→</div>
                            <div>
                                <div class="leg-time">${escapeHtml(leg.arrival_time)}</div>
                                <div class="leg-station">${escapeHtml(leg.arrival_station_name || '-')}</div>
                            </div>
                        </div>
                        <div style="margin-top: 5px;">
                            <span style="color: #c40000; font-weight: bold;">¥${safeNumber(leg.price).toFixed(2)}</span>
                        </div>
                    </div>
                </div>
            `;
            
            if (legIndex < route.legs.length - 1 && route.transfers && route.transfers[legIndex]) {
                const transfer = route.transfers[legIndex];
                legsHtml += `
                    <div class="transfer-connection">
                        <span class="transfer-info-label">换乘站</span>
                        <span class="transfer-connection-time">${escapeHtml(transfer.transfer_station_name || '-')}</span>
                        <span style="color: #8a6d3b; margin: 0 10px;">|</span>
                        <span class="transfer-connection-time">换乘 ${transfer.transfer_minutes} 分钟</span>
                    </div>
                `;
            }
        });
        
        const routeHtml = `
            <div class="transfer-route-header">
                <div>
                    <span class="${badgeClass}">${badgeText}</span>
                    <span style="margin-left: 10px; font-size: 13px; color: #666;">
                        总时长：${formatDuration(route.total_duration_minutes)}
                    </span>
                </div>
            </div>
            <div class="transfer-route-body">
                ${legsHtml}
            </div>
            <div class="transfer-route-footer">
                <span class="route-total-price">¥${safeNumber(route.total_price).toFixed(2)}</span>
                <button class="btn btn-primary book-transfer-btn"
                        data-route-index="${index}">预订车票</button>
            </div>
        `;
        
        routeItem.innerHTML = routeHtml;
        fragment.appendChild(routeItem);
    });
    
    resultsList.appendChild(fragment);
    
    document.querySelectorAll('.book-transfer-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const routeIndex = parseInt(this.dataset.routeIndex);
            const route = data.routes[routeIndex];
            
            if (route.is_direct || (route.transfer_count === 0)) {
                const leg = route.legs[0];
                openSeatSelection(
                    safeNumber(leg.daily_schedule_id),
                    leg.train_number,
                    leg.departure_station_name,
                    leg.arrival_station_name,
                    safeNumber(leg.price)
                );
            } else {
                openTransferSeatSelection(route);
            }
        });
    });
}

function openTransferSeatSelection(route) {
    selectedTransferRoute = route;
    transferSelectedSeats = {};
    
    const modal = document.getElementById('transfer-seat-selection-modal');
    const infoDiv = document.getElementById('transfer-seat-info');
    const legsContainer = document.getElementById('transfer-legs-container');
    
    infoDiv.innerHTML = `
        <div class="seat-selection-info">
            <p><strong>行程：</strong>${escapeHtml(route.legs[0].departure_station_name)} → ${escapeHtml(route.legs[route.legs.length - 1].arrival_station_name)}</p>
            <p><strong>换乘次数：</strong>${route.transfer_count} 次</p>
            <p><strong>总票价：</strong><span style="color: #c40000; font-weight: bold;">¥${safeNumber(route.total_price).toFixed(2)}</span></p>
        </div>
    `;
    
    legsContainer.innerHTML = '';
    
    route.legs.forEach((leg, index) => {
        const legSection = document.createElement('div');
        legSection.className = 'leg-section';
        legSection.dataset.legIndex = index;
        legSection.dataset.dailyScheduleId = safeNumber(leg.daily_schedule_id);
        
        legSection.innerHTML = `
            <div class="leg-section-header">
                <span class="leg-number">第 ${index + 1} 段</span>
                <div>
                    <span style="font-weight: bold; color: #c40000;">${escapeHtml(leg.train_number || '-')}</span>
                    <span style="margin-left: 10px; color: #666;">
                        ${escapeHtml(leg.departure_station_name)} → ${escapeHtml(leg.arrival_station_name)}
                    </span>
                    <span style="margin-left: 10px; color: #999;">
                        ${escapeHtml(leg.departure_time)} - ${escapeHtml(leg.arrival_time)}
                    </span>
                </div>
            </div>
            <div class="transfer-leg-seats" id="leg-seats-${index}">
                <p style="color: #999; font-size: 13px;">座位加载中...</p>
            </div>
        `;
        
        legsContainer.appendChild(legSection);
        
        loadTransferLegSeats(safeNumber(leg.daily_schedule_id), index);
    });
    
    modal.style.display = 'flex';
    
    const confirmBtn = document.getElementById('confirm-transfer-seats-btn');
    confirmBtn.disabled = true;
    confirmBtn.onclick = function() {
        if (Object.keys(transferSelectedSeats).length === route.legs.length) {
            showTransferOrderConfirmModal();
        } else {
            showToast('请为所有行程选择座位', 'info');
        }
    };
}

function loadTransferLegSeats(dailyScheduleId, legIndex) {
    ajaxRequest('GET', '/ticket/daily_schedule/' + dailyScheduleId + '/available_seats', null, function(err, response) {
        if (err) {
            showToast('加载座位信息失败: ' + err.message, 'error');
            return;
        }
        
        displayTransferLegSeats(response.data, legIndex);
    });
}

function displayTransferLegSeats(data, legIndex) {
    const seatsDiv = document.getElementById('leg-seats-' + legIndex);
    
    if (!seatsDiv) return;
    
    if (!data || !data.all_available_seats || data.all_available_seats.length === 0) {
        seatsDiv.innerHTML = `
            <div class="empty-state" style="padding: 15px;">
                <h4 style="color: #999;">暂无可用座位</h4>
            </div>
        `;
        return;
    }
    
    const allSeats = data.all_available_seats;
    const fragment = document.createDocumentFragment();
    const seatGrid = document.createElement('div');
    seatGrid.className = 'seat-grid';
    seatGrid.dataset.legIndex = legIndex;
    
    allSeats.forEach(seat => {
        const seatDiv = document.createElement('div');
        seatDiv.className = 'seat available';
        seatDiv.dataset.legIndex = legIndex;
        seatDiv.dataset.seatId = safeNumber(seat.id);
        seatDiv.dataset.seatNumber = escapeHtml(seat.seat_number);
        seatDiv.textContent = escapeHtml(seat.seat_number);
        
        seatDiv.addEventListener('click', function() {
            selectTransferSeat(this);
        });
        
        seatGrid.appendChild(seatDiv);
    });
    
    fragment.appendChild(seatGrid);
    seatsDiv.innerHTML = '';
    seatsDiv.appendChild(fragment);
}

function selectTransferSeat(element) {
    const legIndex = parseInt(element.dataset.legIndex);
    
    const legSection = element.closest('.leg-section');
    if (!legSection) return;
    
    legSection.querySelectorAll('.seat.selected').forEach(seat => {
        seat.classList.remove('selected');
    });
    
    element.classList.add('selected');
    
    transferSelectedSeats[legIndex] = {
        legIndex: legIndex,
        seatId: safeNumber(element.dataset.seatId),
        seatNumber: element.dataset.seatNumber
    };
    
    const route = selectedTransferRoute;
    if (Object.keys(transferSelectedSeats).length === route.legs.length) {
        document.getElementById('confirm-transfer-seats-btn').disabled = false;
    }
}

function showTransferOrderConfirmModal() {
    closeTransferSeatModal();
    
    const route = selectedTransferRoute;
    let totalPrice = 0;
    let orderInfoHtml = '';
    
    route.legs.forEach((leg, index) => {
        const seat = transferSelectedSeats[index];
        totalPrice += safeNumber(leg.price);
        orderInfoHtml += `
            <p><strong>第 ${index + 1} 段：${escapeHtml(leg.train_number || '-')}</strong></p>
            <p style="margin-left: 20px;">
                ${escapeHtml(leg.departure_station_name)} → ${escapeHtml(leg.arrival_station_name)}
                (${escapeHtml(leg.departure_time)} - ${escapeHtml(leg.arrival_time)})
            </p>
            <p style="margin-left: 20px;">
                座位：${escapeHtml(seat.seatNumber)}，票价：¥${safeNumber(leg.price).toFixed(2)}
            </p>
        `;
    });
    
    const modal = document.getElementById('order-confirm-modal');
    const summaryDiv = document.getElementById('order-summary');
    
    summaryDiv.innerHTML = `
        <div style="background: #f8f9fa; padding: 15px; border-radius: 5px; margin-top: 20px;">
            <h4 style="margin-bottom: 10px;">中转订单信息</h4>
            ${orderInfoHtml}
            <hr style="margin: 15px 0; border: none; border-top: 1px solid #ddd;">
            <p style="font-weight: bold; color: #c40000; font-size: 18px;">
                总票价：¥${totalPrice.toFixed(2)}
            </p>
            <p style="color: #999; font-size: 13px;">
                换乘 ${route.transfer_count} 次
            </p>
        </div>
    `;
    
    const originalSubmitBtn = document.querySelector('#order-confirm-modal .modal-footer .btn-primary');
    originalSubmitBtn.onclick = function() {
        submitTransferOrder();
    };
    
    modal.style.display = 'flex';
}

function submitTransferOrder() {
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
    
    const route = selectedTransferRoute;
    const legsData = [];
    
    route.legs.forEach((leg, index) => {
        const seat = transferSelectedSeats[index];
        if (seat) {
            legsData.push({
                daily_schedule_id: safeNumber(leg.daily_schedule_id),
                seat_id: safeNumber(seat.seatId)
            });
        }
    });
    
    const data = {
        legs: legsData,
        passenger_name: name,
        passenger_id_card: idCard,
        passenger_phone: phone
    };
    
    ajaxRequest('POST', '/booking/transfer', data, function(err, response) {
        if (err) {
            showToast('订单创建失败: ' + err.message, 'error');
            return;
        }
        
        closeOrderConfirmModal();
        showPaymentModal(response.data);
    });
}

function closeTransferSeatModal() {
    document.getElementById('transfer-seat-selection-modal').style.display = 'none';
}

function displaySearchResults(results, travelDate) {
    const resultsSection = document.getElementById('search-results');
    const resultsList = document.getElementById('results-list');
    const resultsSummary = document.getElementById('results-summary');
    
    resultsSection.style.display = 'block';
    resultsSummary.style.display = 'none';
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
    
    const submitBtn = document.querySelector('#order-confirm-modal .modal-footer .btn-primary');
    submitBtn.onclick = function() {
        submitOrder();
    };
    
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
            <h3>订单号: ${escapeHtml(orderData.order_number || orderData.transfer_order_number || '-')}</h3>
            <p style="font-size: 36px; color: #e74c3c; margin: 20px 0;">
                ¥${safeNumber(orderData.total_amount).toFixed(2)}
            </p>
            <p><strong>乘客:</strong> ${escapeHtml(orderData.passenger_name)}</p>
            <p style="color: #999; margin-top: 20px;">请在15分钟内完成支付</p>
        </div>
    `;
    
    infoDiv.innerHTML = infoHtml;
    
    const orderNumberDiv = document.createElement('div');
    orderNumberDiv.id = 'payment-order-number';
    orderNumberDiv.style.display = 'none';
    orderNumberDiv.textContent = escapeHtml(orderData.order_number || orderData.transfer_order_number || '');
    orderNumberDiv.dataset.isTransfer = !!orderData.transfer_order_number;
    infoDiv.appendChild(orderNumberDiv);
    
    modal.style.display = 'flex';
}

function simulatePayment() {
    const orderNumberDiv = document.getElementById('payment-order-number');
    const orderNumber = orderNumberDiv.textContent;
    const isTransfer = orderNumberDiv.dataset.isTransfer === 'true';
    
    let url = '';
    if (isTransfer) {
        url = '/booking/transfer/' + encodeURIComponent(orderNumber) + '/pay';
    } else {
        url = '/booking/order/' + encodeURIComponent(orderNumber) + '/pay';
    }
    
    ajaxRequest('POST', url, null, function(err, response) {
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
                <button class="btn btn-primary pay-order-btn" 
                        data-order-number="${escapeHtml(order.order_number || order.transfer_order_number || '-')}"
                        data-is-transfer="${!!order.transfer_order_number}">立即支付</button>
                <button class="btn btn-danger cancel-order-btn" 
                        data-order-number="${escapeHtml(order.order_number || order.transfer_order_number || '-')}"
                        data-is-transfer="${!!order.transfer_order_number}">取消订单</button>
            `;
        } else if (order.status === '已支付') {
            actionsHtml = `
                <button class="btn btn-warning refund-order-btn" 
                        data-order-number="${escapeHtml(order.order_number || order.transfer_order_number || '-')}"
                        data-is-transfer="${!!order.transfer_order_number}">申请退款</button>
            `;
        }
        
        let orderInfoHtml = '';
        if (order.transfer_order_number && order.items && order.items.length > 0) {
            orderInfoHtml = `
                <div class="order-info">
                    <label>订单类型</label>
                    <p style="color: #f0ad4e; font-weight: bold;">中转订单 (${order.transfer_count}次换乘)</p>
                </div>
            `;
            order.items.forEach((item, idx) => {
                const itemSchedule = item.order_info ? item.order_info.schedule_info || {} : {};
                orderInfoHtml += `
                    <div class="order-info">
                        <label>第${idx + 1}段</label>
                        <p>${escapeHtml(itemSchedule.train_number || '-')}: ${escapeHtml(itemSchedule.departure_station_name || '-')} → ${escapeHtml(itemSchedule.arrival_station_name || '-')}</p>
                    </div>
                `;
            });
        } else {
            orderInfoHtml = `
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
                    <label>座位</label>
                    <p>${escapeHtml(order.seat_number || '-')}</p>
                </div>
            `;
        }
        
        const orderHtml = `
            <div class="order-header">
                <div>
                    <span class="order-number">订单号: ${escapeHtml(order.order_number || order.transfer_order_number || '-')}</span>
                </div>
                <span class="status-badge ${statusClass}">${escapeHtml(order.status)}</span>
            </div>
            <div class="order-body">
                ${orderInfoHtml}
                <div class="order-info">
                    <label>乘客</label>
                    <p>${escapeHtml(order.passenger_name)}</p>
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
            const orderNumber = this.dataset.orderNumber;
            const isTransfer = this.dataset.isTransfer === 'true';
            payOrder(orderNumber, isTransfer);
        });
    });
    
    document.querySelectorAll('.cancel-order-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const orderNumber = this.dataset.orderNumber;
            const isTransfer = this.dataset.isTransfer === 'true';
            cancelOrder(orderNumber, isTransfer);
        });
    });
    
    document.querySelectorAll('.refund-order-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const orderNumber = this.dataset.orderNumber;
            const isTransfer = this.dataset.isTransfer === 'true';
            refundOrder(orderNumber, isTransfer);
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

function payOrder(orderNumber, isTransfer) {
    let url = '';
    if (isTransfer) {
        url = '/booking/transfer/' + encodeURIComponent(orderNumber) + '/pay';
    } else {
        url = '/booking/order/' + encodeURIComponent(orderNumber) + '/pay';
    }
    
    ajaxRequest('POST', url, null, function(err, response) {
        if (err) {
            showToast('支付失败: ' + err.message, 'error');
            return;
        }
        
        showToast('支付成功！', 'success');
        searchOrders();
    });
}

function cancelOrder(orderNumber, isTransfer) {
    if (!confirm('确定要取消该订单吗？')) return;
    
    let url = '';
    if (isTransfer) {
        url = '/booking/transfer/' + encodeURIComponent(orderNumber) + '/cancel';
    } else {
        url = '/booking/order/' + encodeURIComponent(orderNumber) + '/cancel';
    }
    
    ajaxRequest('POST', url, null, function(err, response) {
        if (err) {
            showToast('取消失败: ' + err.message, 'error');
            return;
        }
        
        showToast('订单已取消', 'success');
        searchOrders();
    });
}

function refundOrder(orderNumber, isTransfer) {
    if (!confirm('确定要申请退款吗？')) return;
    
    let url = '';
    if (isTransfer) {
        url = '/booking/transfer/' + encodeURIComponent(orderNumber) + '/refund';
    } else {
        url = '/booking/order/' + encodeURIComponent(orderNumber) + '/refund';
    }
    
    ajaxRequest('POST', url, null, function(err, response) {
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
