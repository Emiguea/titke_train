const API_BASE = '/api';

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

function showAdminSection(sectionName) {
    document.querySelectorAll('.menu-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    event.target.classList.add('active');
    
    document.querySelectorAll('.admin-section').forEach(section => {
        section.style.display = 'none';
    });
    document.getElementById(sectionName + '-section').style.display = 'block';
    
    switch(sectionName) {
        case 'statistics':
            loadStatistics();
            break;
        case 'stations':
            loadStations();
            break;
        case 'trains':
            loadTrains();
            break;
        case 'schedules':
            loadSchedules();
            break;
        case 'generate':
            loadSchedulesForGenerate();
            break;
        case 'orders':
            loadAllOrders();
            break;
        case 'backup':
            loadBackups();
            break;
    }
}

function loadStatistics() {
    ajaxRequest('GET', '/admin/statistics', null, function(err, response) {
        if (err) {
            showToast('加载统计数据失败: ' + err.message, 'error');
            return;
        }
        
        const data = response.data;
        const statsDiv = document.getElementById('statistics-data');
        
        const statsHtml = `
            <div class="statistics-grid">
                <div class="stat-card">
                    <div class="stat-label">站点数量</div>
                    <div class="stat-value">${safeNumber(data.stations)}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">车次数量</div>
                    <div class="stat-value">${safeNumber(data.trains)}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">路线数量</div>
                    <div class="stat-value">${safeNumber(data.schedules)}</div>
                </div>
                <div class="stat-card">
                    <div class="stat-label">今日出发</div>
                    <div class="stat-value">${safeNumber(data.today_departures)}</div>
                </div>
            </div>
            <div style="margin-top: 30px;">
                <h3>订单统计</h3>
                <div class="statistics-grid" style="margin-top: 20px;">
                    <div class="stat-card">
                        <div class="stat-label">总订单数</div>
                        <div class="stat-value">${safeNumber(data.total_orders)}</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">已支付订单</div>
                        <div class="stat-value">${safeNumber(data.paid_orders)}</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">总营收</div>
                        <div class="stat-value">¥${safeNumber(data.total_revenue).toFixed(2)}</div>
                    </div>
                </div>
            </div>
        `;
        
        statsDiv.innerHTML = statsHtml;
    });
}

function loadStations() {
    ajaxRequest('GET', '/admin/stations', null, function(err, response) {
        if (err) {
            showToast('加载站点列表失败: ' + err.message, 'error');
            return;
        }
        
        displayStations(response.data || []);
    });
}

function displayStations(stations) {
    const tbody = document.getElementById('stations-table-body');
    tbody.innerHTML = '';
    
    if (!stations || stations.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 20px;">暂无站点数据</td></tr>';
        return;
    }
    
    const fragment = document.createDocumentFragment();
    
    stations.forEach(station => {
        const tr = document.createElement('tr');
        const statusClass = station.is_active ? 'status-active' : 'status-inactive';
        const statusText = station.is_active ? '启用' : '禁用';
        
        tr.innerHTML = `
            <td>${escapeHtml(station.station_code)}</td>
            <td>${escapeHtml(station.station_name)}</td>
            <td>${escapeHtml(station.city || '-')}</td>
            <td>${escapeHtml(station.province || '-')}</td>
            <td><span class="status-badge ${statusClass}">${escapeHtml(statusText)}</span></td>
            <td>
                <button class="btn btn-small toggle-station-btn" 
                        data-station-id="${safeNumber(station.id)}"
                        data-is-active="${station.is_active}">
                    ${station.is_active ? '禁用' : '启用'}
                </button>
                <button class="btn btn-small btn-danger delete-station-btn" 
                        data-station-id="${safeNumber(station.id)}">
                    删除
                </button>
            </td>
        `;
        
        fragment.appendChild(tr);
    });
    
    tbody.appendChild(fragment);
    
    document.querySelectorAll('.toggle-station-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const id = parseInt(this.dataset.stationId);
            const isActive = this.dataset.isActive === 'true';
            toggleStationStatus(id, !isActive);
        });
    });
    
    document.querySelectorAll('.delete-station-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const id = parseInt(this.dataset.stationId);
            deleteStation(id);
        });
    });
}

function showAddStationModal() {
    document.getElementById('add-station-modal').style.display = 'flex';
}

function closeAddStationModal() {
    document.getElementById('add-station-modal').style.display = 'none';
    document.getElementById('add-station-form').reset();
}

function submitAddStation() {
    const code = document.getElementById('new_station_code').value.trim();
    const name = document.getElementById('new_station_name').value.trim();
    const city = document.getElementById('new_city').value.trim();
    const province = document.getElementById('new_province').value.trim();
    
    if (!code || !name) {
        showToast('站点代码和名称为必填项', 'error');
        return;
    }
    
    const codeRegex = /^[A-Z]{2,5}$/;
    if (!codeRegex.test(code)) {
        showToast('站点代码必须为2-5个大写字母', 'error');
        return;
    }
    
    const data = {
        station_code: code,
        station_name: name,
        city: city,
        province: province
    };
    
    ajaxRequest('POST', '/admin/stations', data, function(err, response) {
        if (err) {
            showToast('添加失败: ' + err.message, 'error');
            return;
        }
        
        showToast('站点添加成功', 'success');
        closeAddStationModal();
        loadStations();
    });
}

function toggleStationStatus(id, isActive) {
    ajaxRequest('PUT', '/admin/stations/' + id, { is_active: isActive }, function(err, response) {
        if (err) {
            showToast('操作失败: ' + err.message, 'error');
            return;
        }
        
        showToast('状态更新成功', 'success');
        loadStations();
    });
}

function deleteStation(id) {
    if (!confirm('确定要删除该站点吗？此操作不可撤销。')) return;
    
    ajaxRequest('DELETE', '/admin/stations/' + id, null, function(err, response) {
        if (err) {
            showToast('删除失败: ' + err.message, 'error');
            return;
        }
        
        showToast('站点删除成功', 'success');
        loadStations();
    });
}

function loadTrains() {
    ajaxRequest('GET', '/admin/trains', null, function(err, response) {
        if (err) {
            showToast('加载车次列表失败: ' + err.message, 'error');
            return;
        }
        
        displayTrains(response.data || []);
    });
}

function displayTrains(trains) {
    const tbody = document.getElementById('trains-table-body');
    tbody.innerHTML = '';
    
    if (!trains || trains.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" style="text-align: center; padding: 20px;">暂无车次数据</td></tr>';
        return;
    }
    
    const fragment = document.createDocumentFragment();
    
    trains.forEach(train => {
        const tr = document.createElement('tr');
        const statusClass = train.is_active ? 'status-active' : 'status-inactive';
        const statusText = train.is_active ? '启用' : '禁用';
        
        tr.innerHTML = `
            <td>${escapeHtml(train.train_number)}</td>
            <td>${escapeHtml(train.train_type)}</td>
            <td>${safeNumber(train.total_seats)}</td>
            <td><span class="status-badge ${statusClass}">${escapeHtml(statusText)}</span></td>
            <td>
                <button class="btn btn-small toggle-train-btn" 
                        data-train-id="${safeNumber(train.id)}"
                        data-is-active="${train.is_active}">
                    ${train.is_active ? '禁用' : '启用'}
                </button>
                <button class="btn btn-small btn-danger delete-train-btn" 
                        data-train-id="${safeNumber(train.id)}">
                    删除
                </button>
            </td>
        `;
        
        fragment.appendChild(tr);
    });
    
    tbody.appendChild(fragment);
    
    document.querySelectorAll('.toggle-train-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const id = parseInt(this.dataset.trainId);
            const isActive = this.dataset.isActive === 'true';
            toggleTrainStatus(id, !isActive);
        });
    });
    
    document.querySelectorAll('.delete-train-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const id = parseInt(this.dataset.trainId);
            deleteTrain(id);
        });
    });
}

function showAddTrainModal() {
    document.getElementById('add-train-modal').style.display = 'flex';
}

function closeAddTrainModal() {
    document.getElementById('add-train-modal').style.display = 'none';
    document.getElementById('add-train-form').reset();
}

function submitAddTrain() {
    const number = document.getElementById('new_train_number').value.trim();
    const type = document.getElementById('new_train_type').value;
    const totalSeats = parseInt(document.getElementById('new_total_seats').value) || 100;
    
    if (!number) {
        showToast('车次号为必填项', 'error');
        return;
    }
    
    const data = {
        train_number: number,
        train_type: type,
        total_seats: totalSeats
    };
    
    ajaxRequest('POST', '/admin/trains', data, function(err, response) {
        if (err) {
            showToast('添加失败: ' + err.message, 'error');
            return;
        }
        
        showToast('车次添加成功', 'success');
        closeAddTrainModal();
        loadTrains();
    });
}

function toggleTrainStatus(id, isActive) {
    ajaxRequest('PUT', '/admin/trains/' + id, { is_active: isActive }, function(err, response) {
        if (err) {
            showToast('操作失败: ' + err.message, 'error');
            return;
        }
        
        showToast('状态更新成功', 'success');
        loadTrains();
    });
}

function deleteTrain(id) {
    if (!confirm('确定要删除该车次吗？此操作不可撤销。')) return;
    
    ajaxRequest('DELETE', '/admin/trains/' + id, null, function(err, response) {
        if (err) {
            showToast('删除失败: ' + err.message, 'error');
            return;
        }
        
        showToast('车次删除成功', 'success');
        loadTrains();
    });
}

function loadSchedules() {
    ajaxRequest('GET', '/admin/schedules', null, function(err, response) {
        if (err) {
            showToast('加载路线列表失败: ' + err.message, 'error');
            return;
        }
        
        displaySchedules(response.data || []);
    });
}

function displaySchedules(schedules) {
    const tbody = document.getElementById('schedules-table-body');
    tbody.innerHTML = '';
    
    if (!schedules || schedules.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" style="text-align: center; padding: 20px;">暂无路线数据</td></tr>';
        return;
    }
    
    const fragment = document.createDocumentFragment();
    
    schedules.forEach(schedule => {
        const tr = document.createElement('tr');
        const statusClass = schedule.is_active ? 'status-active' : 'status-inactive';
        const statusText = schedule.is_active ? '启用' : '禁用';
        
        tr.innerHTML = `
            <td>${escapeHtml(schedule.train_number)}</td>
            <td>${escapeHtml(schedule.departure_station_name)}</td>
            <td>${escapeHtml(schedule.arrival_station_name)}</td>
            <td>${escapeHtml(schedule.departure_time)}</td>
            <td>${escapeHtml(schedule.arrival_time)}</td>
            <td>¥${safeNumber(schedule.price).toFixed(2)}</td>
            <td><span class="status-badge ${statusClass}">${escapeHtml(statusText)}</span></td>
            <td>
                <button class="btn btn-small toggle-schedule-btn" 
                        data-schedule-id="${safeNumber(schedule.id)}"
                        data-is-active="${schedule.is_active}">
                    ${schedule.is_active ? '禁用' : '启用'}
                </button>
                <button class="btn btn-small btn-danger delete-schedule-btn" 
                        data-schedule-id="${safeNumber(schedule.id)}">
                    删除
                </button>
            </td>
        `;
        
        fragment.appendChild(tr);
    });
    
    tbody.appendChild(fragment);
    
    document.querySelectorAll('.toggle-schedule-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const id = parseInt(this.dataset.scheduleId);
            const isActive = this.dataset.isActive === 'true';
            toggleScheduleStatus(id, !isActive);
        });
    });
    
    document.querySelectorAll('.delete-schedule-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const id = parseInt(this.dataset.scheduleId);
            deleteSchedule(id);
        });
    });
}

function loadSchedulesForGenerate() {
    const select = document.getElementById('generate_schedule_id');
    select.innerHTML = '<option value="">全部路线</option>';
    
    ajaxRequest('GET', '/admin/schedules', null, function(err, response) {
        if (err) return;
        
        const schedules = response.data || [];
        schedules.forEach(schedule => {
            const option = document.createElement('option');
            option.value = safeNumber(schedule.id);
            option.textContent = escapeHtml(schedule.train_number) + ' - ' + 
                                  escapeHtml(schedule.departure_station_name) + '→' + 
                                  escapeHtml(schedule.arrival_station_name);
            select.appendChild(option);
        });
    });
}

function showAddScheduleModal() {
    const trainSelect = document.getElementById('new_schedule_train');
    const depSelect = document.getElementById('new_schedule_departure');
    const arrSelect = document.getElementById('new_schedule_arrival');
    
    trainSelect.innerHTML = '<option value="">请选择车次</option>';
    depSelect.innerHTML = '<option value="">请选择出发站</option>';
    arrSelect.innerHTML = '<option value="">请选择到达站</option>';
    
    ajaxRequest('GET', '/admin/trains', null, function(err, response) {
        if (!err && response.data) {
            response.data.forEach(train => {
                const option = document.createElement('option');
                option.value = escapeHtml(train.train_number);
                option.textContent = escapeHtml(train.train_number) + ' (' + escapeHtml(train.train_type) + ')';
                trainSelect.appendChild(option);
            });
        }
    });
    
    ajaxRequest('GET', '/admin/stations', null, function(err, response) {
        if (!err && response.data) {
            response.data.forEach(station => {
                const option1 = document.createElement('option');
                option1.value = escapeHtml(station.station_code);
                option1.textContent = escapeHtml(station.station_name) + ' (' + escapeHtml(station.station_code) + ')';
                depSelect.appendChild(option1);
                
                const option2 = document.createElement('option');
                option2.value = escapeHtml(station.station_code);
                option2.textContent = escapeHtml(station.station_name) + ' (' + escapeHtml(station.station_code) + ')';
                arrSelect.appendChild(option2);
            });
        }
    });
    
    document.getElementById('add-schedule-modal').style.display = 'flex';
}

function closeAddScheduleModal() {
    document.getElementById('add-schedule-modal').style.display = 'none';
    document.getElementById('add-schedule-form').reset();
}

function submitAddSchedule() {
    const train = document.getElementById('new_schedule_train').value;
    const depStation = document.getElementById('new_schedule_departure').value;
    const arrStation = document.getElementById('new_schedule_arrival').value;
    const depTime = document.getElementById('new_departure_time').value;
    const arrTime = document.getElementById('new_arrival_time').value;
    const price = parseFloat(document.getElementById('new_price').value) || 0;
    const distance = parseFloat(document.getElementById('new_distance').value) || 0;
    
    if (!train || !depStation || !arrStation || !depTime || !arrTime) {
        showToast('请填写所有必填项', 'error');
        return;
    }
    
    if (depStation === arrStation) {
        showToast('出发站和到达站不能相同', 'error');
        return;
    }
    
    const data = {
        train_number: train,
        departure_station_code: depStation,
        arrival_station_code: arrStation,
        departure_time: depTime,
        arrival_time: arrTime,
        price: price,
        distance_km: distance
    };
    
    ajaxRequest('POST', '/admin/schedules', data, function(err, response) {
        if (err) {
            showToast('添加失败: ' + err.message, 'error');
            return;
        }
        
        showToast('路线添加成功', 'success');
        closeAddScheduleModal();
        loadSchedules();
    });
}

function toggleScheduleStatus(id, isActive) {
    ajaxRequest('PUT', '/admin/schedules/' + id, { is_active: isActive }, function(err, response) {
        if (err) {
            showToast('操作失败: ' + err.message, 'error');
            return;
        }
        
        showToast('状态更新成功', 'success');
        loadSchedules();
    });
}

function deleteSchedule(id) {
    if (!confirm('确定要删除该路线吗？此操作不可撤销。')) return;
    
    ajaxRequest('DELETE', '/admin/schedules/' + id, null, function(err, response) {
        if (err) {
            showToast('删除失败: ' + err.message, 'error');
            return;
        }
        
        showToast('路线删除成功', 'success');
        loadSchedules();
    });
}

document.getElementById('generate-form').addEventListener('submit', function(e) {
    e.preventDefault();
    
    const startDate = document.getElementById('generate_start_date').value;
    const endDate = document.getElementById('generate_end_date').value;
    const scheduleId = document.getElementById('generate_schedule_id').value;
    
    if (!startDate || !endDate) {
        showToast('请选择开始日期和结束日期', 'error');
        return;
    }
    
    const start = new Date(startDate);
    const end = new Date(endDate);
    const maxDays = 30;
    const dayDiff = Math.ceil((end - start) / (1000 * 60 * 60 * 24));
    
    if (dayDiff > maxDays) {
        showToast('生成日期范围不能超过' + maxDays + '天', 'error');
        return;
    }
    
    const data = {
        start_date: startDate,
        end_date: endDate
    };
    
    if (scheduleId) {
        data.schedule_id = parseInt(scheduleId);
    }
    
    ajaxRequest('POST', '/admin/generate_daily_schedules', data, function(err, response) {
        if (err) {
            showToast('生成失败: ' + err.message, 'error');
            return;
        }
        
        showToast('成功生成' + safeNumber(response.generated_count) + '个班次', 'success');
    });
});

function loadAllOrders() {
    ajaxRequest('GET', '/booking/orders', null, function(err, response) {
        if (err) {
            showToast('加载订单列表失败: ' + err.message, 'error');
            return;
        }
        
        displayAllOrders(response.data || []);
    });
}

function displayAllOrders(orders) {
    const tbody = document.getElementById('orders-table-body');
    tbody.innerHTML = '';
    
    if (!orders || orders.length === 0) {
        tbody.innerHTML = '<tr><td colspan="9" style="text-align: center; padding: 20px;">暂无订单数据</td></tr>';
        return;
    }
    
    const fragment = document.createDocumentFragment();
    
    orders.forEach(order => {
        const scheduleInfo = order.schedule_info || {};
        const statusClass = getStatusClass(order.status);
        
        const tr = document.createElement('tr');
        
        let actionsHtml = '';
        if (order.status === '待支付') {
            actionsHtml = `
                <button class="btn btn-small admin-pay-btn" data-order-number="${escapeHtml(order.order_number)}">支付</button>
                <button class="btn btn-small btn-danger admin-cancel-btn" data-order-number="${escapeHtml(order.order_number)}">取消</button>
            `;
        } else if (order.status === '已支付') {
            actionsHtml = `
                <button class="btn btn-small btn-warning admin-refund-btn" data-order-number="${escapeHtml(order.order_number)}">退款</button>
            `;
        }
        
        tr.innerHTML = `
            <td>${escapeHtml(order.order_number)}</td>
            <td>${escapeHtml(order.passenger_name)}</td>
            <td>${escapeHtml(scheduleInfo.train_number || '-')}</td>
            <td>${escapeHtml(order.travel_date || '-')}</td>
            <td>${escapeHtml(order.seat_number || '-')}</td>
            <td>¥${safeNumber(order.total_amount).toFixed(2)}</td>
            <td><span class="status-badge ${statusClass}">${escapeHtml(order.status)}</span></td>
            <td>${actionsHtml}</td>
        `;
        
        fragment.appendChild(tr);
    });
    
    tbody.appendChild(fragment);
    
    document.querySelectorAll('.admin-pay-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            adminPayOrder(this.dataset.orderNumber);
        });
    });
    
    document.querySelectorAll('.admin-cancel-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            adminCancelOrder(this.dataset.orderNumber);
        });
    });
    
    document.querySelectorAll('.admin-refund-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            adminRefundOrder(this.dataset.orderNumber);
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

function adminPayOrder(orderNumber) {
    ajaxRequest('POST', '/booking/order/' + encodeURIComponent(orderNumber) + '/pay', null, function(err, response) {
        if (err) {
            showToast('操作失败: ' + err.message, 'error');
            return;
        }
        
        showToast('支付成功', 'success');
        loadAllOrders();
    });
}

function adminCancelOrder(orderNumber) {
    if (!confirm('确定要取消该订单吗？')) return;
    
    ajaxRequest('POST', '/booking/order/' + encodeURIComponent(orderNumber) + '/cancel', null, function(err, response) {
        if (err) {
            showToast('操作失败: ' + err.message, 'error');
            return;
        }
        
        showToast('订单已取消', 'success');
        loadAllOrders();
    });
}

function adminRefundOrder(orderNumber) {
    if (!confirm('确定要对该订单进行退款吗？')) return;
    
    ajaxRequest('POST', '/booking/order/' + encodeURIComponent(orderNumber) + '/refund', null, function(err, response) {
        if (err) {
            showToast('操作失败: ' + err.message, 'error');
            return;
        }
        
        showToast('退款成功', 'success');
        loadAllOrders();
    });
}

function backupDatabase() {
    ajaxRequest('POST', '/admin/backup', null, function(err, response) {
        if (err) {
            showToast('备份失败: ' + err.message, 'error');
            return;
        }
        
        showToast('备份成功: ' + escapeHtml(response.backup_file), 'success');
        loadBackups();
    });
}

function loadBackups() {
    ajaxRequest('GET', '/admin/backups', null, function(err, response) {
        if (err) {
            showToast('加载备份列表失败: ' + err.message, 'error');
            return;
        }
        
        displayBackups(response.data || []);
    });
}

function displayBackups(backups) {
    const tbody = document.getElementById('backups-table-body');
    tbody.innerHTML = '';
    
    if (!backups || backups.length === 0) {
        tbody.innerHTML = '<tr><td colspan="4" style="text-align: center; padding: 20px;">暂无备份文件</td></tr>';
        return;
    }
    
    const fragment = document.createDocumentFragment();
    
    backups.forEach(backup => {
        const tr = document.createElement('tr');
        const sizeKB = (safeNumber(backup.size) / 1024).toFixed(2);
        
        tr.innerHTML = `
            <td>${escapeHtml(backup.filename)}</td>
            <td>${sizeKB} KB</td>
            <td>${escapeHtml(backup.created_at)}</td>
            <td>
                <button class="btn btn-small restore-btn" data-filename="${escapeHtml(backup.filename)}">恢复</button>
            </td>
        `;
        
        fragment.appendChild(tr);
    });
    
    tbody.appendChild(fragment);
    
    document.querySelectorAll('.restore-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            restoreBackup(this.dataset.filename);
        });
    });
}

function restoreBackup(filename) {
    if (!confirm('确定要从备份 "' + filename + '" 恢复数据吗？\n当前数据将被备份后覆盖。')) return;
    
    ajaxRequest('POST', '/admin/restore/' + encodeURIComponent(filename), null, function(err, response) {
        if (err) {
            showToast('恢复失败: ' + err.message, 'error');
            return;
        }
        
        showToast('数据恢复成功，请刷新页面', 'success');
        setTimeout(() => {
            location.reload();
        }, 2000);
    });
}

document.querySelectorAll('.modal').forEach(modal => {
    modal.addEventListener('click', function(e) {
        if (e.target === this) {
            this.style.display = 'none';
        }
    });
});

document.addEventListener('DOMContentLoaded', function() {
    loadStatistics();
    
    const today = new Date();
    const dateStr = today.toISOString().split('T')[0];
    document.getElementById('generate_start_date').value = dateStr;
    document.getElementById('generate_end_date').value = dateStr;
});
