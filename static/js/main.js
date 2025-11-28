//     document.addEventListener('DOMContentLoaded', function () {
//     const indicator = document.getElementById('indicator');
//     const infoIndicator = document.getElementById('info_indicator');

//     // Start → зелёный + "ON"
//     document.getElementById('start').addEventListener('click', function (e) {
//         e.preventDefault();
//         indicator.style.backgroundColor = "#00FF11";
//         infoIndicator.textContent = "ON";
//         infoIndicator.style.color = "#000000";
//     });

//     // Stop → красный + "OFF"
//     document.getElementById('stop').addEventListener('click', function (e) {
//         e.preventDefault();
//         indicator.style.backgroundColor = "#FF0000";
//         infoIndicator.textContent = "OFF";
//         infoIndicator.style.color = "#ffffff";
//     });

//     // Restart → жёлтый + "RESTART"
//     document.getElementById('restart').addEventListener('click', function (e) {
//         e.preventDefault();
//         indicator.style.backgroundColor = "#FFFF00"; // жёлтый
//         infoIndicator.textContent = "RESTART";
//         infoIndicator.textColor = "#000000";
//     });

//     // Reboot → тёмно-фиолетовый + "REBOOT"
//     document.getElementById('reboot').addEventListener('click', function (e) {
//         e.preventDefault();
//         indicator.style.backgroundColor = "#4B0082"; // тёмно-фиолетовый (Indigo)
//         infoIndicator.textContent = "REBOOT";
//         infoIndicator.style.color = "#ffffff";
//     });
// });
        
        // Обновление времени
        function updateTime() {
            const now = new Date();
            const hours = String(now.getHours()).padStart(2, '0');
            const minutes = String(now.getMinutes()).padStart(2, '0');
            document.getElementById('HH-MM').textContent = `${hours}:${minutes}`;
        }
        setInterval(updateTime, 1000);
        updateTime();

        // Загрузка COM-портов
        async function loadComPorts() {
            try {
                const response = await fetch('/api/ports');
                const data = await response.json();
                const select = document.getElementById('com-port-select');
                select.innerHTML = '<option value="">Выберите порт...</option>';
                data.ports.forEach(port => {
                    const option = document.createElement('option');
                    option.value = port;
                    option.textContent = port;
                    select.appendChild(option);
                });
            } catch (error) {
                showMessage('Ошибка загрузки COM-портов: ' + error.message, 'error');
            }
        }

        // Подключение COM-порта
        async function connectComPort() {
            const port = document.getElementById('com-port-select').value;
            if (!port) {
                showMessage('Выберите COM-порт', 'error');
                return;
            }
            try {
                const response = await fetch('/api/init_port', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({port: port})
                });
                const data = await response.json();
                if (data.success) {
                    showMessage(`COM-порт ${port} подключен`, 'success');
                    updateStats();
                } else {
                    showMessage('Ошибка подключения: ' + data.error, 'error');
                }
            } catch (error) {
                showMessage('Ошибка подключения: ' + error.message, 'error');
            }
        }

        // Управление системой
        async function controlSystem(action) {
            try {
                const response = await fetch(`/api/${action}`, {method: 'POST'});
                const data = await response.json();
                showMessage(data.message || data.status, 'success');
                
                // Обновляем статус распознавания
                const statusEl = document.getElementById('recognition-status');
                if (action === 'start') {
                    statusEl.textContent = 'ACTIVE';
                    statusEl.className = 'recognition-status status-active';
                    document.getElementById('info_indicator').textContent = 'ON';
                } else if (action === 'stop') {
                    statusEl.textContent = 'INACTIVE';
                    statusEl.className = 'recognition-status status-inactive';
                    document.getElementById('info_indicator').textContent = 'OFF';
                }
                
                updateStats();
            } catch (error) {
                showMessage('Ошибка: ' + error.message, 'error');
            }
        }

        // Добавление пользователя
        async function addUser() {
            const name = document.getElementById('user-name').value.trim();
            const imageFile = document.getElementById('user-image').files[0];
            
            if (!name) {
                showMessage('Введите имя пользователя', 'error');
                return;
            }
            
            if (!imageFile) {
                showMessage('Выберите изображение', 'error');
                return;
            }
            
            const formData = new FormData();
            formData.append('name', name);
            formData.append('image', imageFile);
            
            try {
                const response = await fetch('/api/add_user', {
                    method: 'POST',
                    body: formData
                });
                const data = await response.json();
                
                if (data.success) {
                    showMessage(`Пользователь ${data.name} успешно добавлен`, 'success');
                    document.getElementById('user-name').value = '';
                    document.getElementById('user-image').value = '';
                    loadUsers();
                    updateStats();
                } else {
                    showMessage('Ошибка: ' + (data.error || 'Неизвестная ошибка'), 'error');
                }
            } catch (error) {
                showMessage('Ошибка добавления пользователя: ' + error.message, 'error');
            }
        }

        // Удаление пользователя
        async function deleteUser(name) {
            if (!confirm(`Удалить пользователя ${name}?`)) {
                return;
            }
            
            try {
                const response = await fetch('/api/delete_user', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({name: name})
                });
                const data = await response.json();
                
                if (data.success) {
                    showMessage(`Пользователь ${name} удален`, 'success');
                    loadUsers();
                    updateStats();
                } else {
                    showMessage('Ошибка удаления: ' + (data.error || 'Неизвестная ошибка'), 'error');
                }
            } catch (error) {
                showMessage('Ошибка удаления: ' + error.message, 'error');
            }
        }

        // Загрузка списка пользователей
        async function loadUsers() {
            try {
                const response = await fetch('/api/users');
                const data = await response.json();
                const userList = document.getElementById('user-list');
                userList.innerHTML = '';
                
                if (data.users.length === 0) {
                    userList.innerHTML = '<p>Нет зарегистрированных пользователей</p>';
                    return;
                }
                
                data.users.forEach(user => {
                    const card = document.createElement('div');
                    card.className = 'user-card';
                    const imageUrl = user.image_url || '/user_images/default.jpg';
                    card.innerHTML = `
                        <div style="position: relative; display: inline-block;">
                            <img src="${imageUrl}" alt="${user.name}" 
                                 onerror="this.src='/user_images/${user.name}.jpg'; this.onerror=null;" 
                                 style="width:100px;height:100px;object-fit:cover;border-radius:50%;margin:0 auto 10px;display:block;">
                            <input type="file" id="photo-${user.name}" accept="image/*" style="display:none;" 
                                   onchange="updateUserPhoto('${user.name}', this.files[0])">
                            <button onclick="document.getElementById('photo-${user.name}').click()" 
                                    style="position:absolute;bottom:0;right:0;background:#007bff;color:white;border:none;border-radius:50%;width:30px;height:30px;cursor:pointer;font-size:12px;" 
                                    title="Обновить фото">📷</button>
                        </div>
                        <h3>${user.name}</h3>
                        <p>Сканирований: ${user.total_scans}</p>
                        <p>Образцов: ${user.embedding_count}</p>
                        <button onclick="deleteUser('${user.name}')">Удалить</button>
                    `;
                    userList.appendChild(card);
                });
            } catch (error) {
                console.error('Ошибка загрузки пользователей:', error);
            }
        }

        // Обновление статистики
        async function updateStats() {
            try {
                const response = await fetch('/api/stats');
                const data = await response.json();
                
                document.getElementById('total-users').textContent = data.total_users || 0;
                document.getElementById('total-scans').textContent = data.total_scans || 0;
                document.getElementById('camera-status').textContent = data.camera_active ? 'Active' : 'Inactive';
                document.getElementById('com-port-status').textContent = data.com_port_connected ? 'Connected' : 'Not Connected';
            } catch (error) {
                console.error('Ошибка обновления статистики:', error);
            }
        }

        // Показ сообщений
        function showMessage(text, type) {
            const messageEl = document.getElementById('message');
            messageEl.textContent = text;
            messageEl.className = `message ${type}`;
            messageEl.style.display = 'block';
            setTimeout(() => {
                messageEl.style.display = 'none';
            }, 5000);
        }

        // Показ статистики
        function showStatistics() {
            alert('Статистика системы:\n\n' +
                  'Всего пользователей: ' + document.getElementById('total-users').textContent + '\n' +
                  'Всего сканирований: ' + document.getElementById('total-scans').textContent);
        }

        // Обновление фото пользователя
        async function updateUserPhoto(name, file) {
            if (!file) {
                return;
            }
            
            const formData = new FormData();
            formData.append('name', name);
            formData.append('image', file);
            
            try {
                const response = await fetch('/api/update_user_image', {
                    method: 'POST',
                    body: formData
                });
                const data = await response.json();
                
                if (data.success) {
                    showMessage(`Фото пользователя ${name} обновлено`, 'success');
                    // Обновляем изображение в карточке
                    const cards = document.querySelectorAll('.user-card');
                    cards.forEach(card => {
                        const h3 = card.querySelector('h3');
                        if (h3 && h3.textContent === name) {
                            const img = card.querySelector('img');
                            if (img) {
                                img.src = data.image_url + '?t=' + new Date().getTime(); // Добавляем timestamp для обновления
                            }
                        }
                    });
                } else {
                    showMessage('Ошибка обновления фото: ' + (data.error || 'Неизвестная ошибка'), 'error');
                }
            } catch (error) {
                showMessage('Ошибка обновления фото: ' + error.message, 'error');
            }
        }

        // Поиск
        document.getElementById('search-input').addEventListener('input', function(e) {
            const searchTerm = e.target.value.toLowerCase();
            const cards = document.querySelectorAll('.user-card');
            cards.forEach(card => {
                const name = card.querySelector('h3').textContent.toLowerCase();
                card.style.display = name.includes(searchTerm) ? 'block' : 'none';
            });
        });

        // Инициализация при загрузке
        window.addEventListener('load', function() {
            loadComPorts();
            loadUsers();
            updateStats();
            setInterval(updateStats, 5000); // Обновление каждые 5 секунд
        });

        // Обработка ошибок загрузки видео
        document.getElementById('video-stream').addEventListener('error', function() {
            this.src = 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="640" height="480"%3E%3Crect fill="%23000" width="640" height="480"/%3E%3Ctext x="50%25" y="50%25" text-anchor="middle" dy=".3em" fill="white" font-family="Arial" font-size="20"%3ECamera Error%3C/text%3E%3C/svg%3E';
        });