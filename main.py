import sys
import os
import csv
from datetime import datetime
import cv2
import face_recognition

from PyQt5.QtWidgets import QApplication, QWidget, QMessageBox
from PyQt5.QtCore import QTimer
from PyQt5.QtGui import QImage, QPixmap

# Импортируем скомпилированные интерфейсы всех модулей
from start_window_ui import Ui_Form
from form_registration_ui import Ui_Form as Ui_Registration
from auth_window_ui import Ui_Form as Ui_Auth
from form_management_ui import Ui_Form as Ui_Management  # Форма управления (Модуль В)
from form_instruction_ui import Ui_Form as Ui_Instruction  # Форма инструкции (Модуль Б)


# ------------------ ОКНО ИНСТРУКЦИИ (МОДУЛЬ Б) ------------------
class InstructionWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.ui = Ui_Instruction()
        self.ui.setupUi(self)

        # Привязываем кнопку закрытия, если она есть в дизайнере
        if hasattr(self.ui, 'btnClose'):
            self.ui.btnClose.clicked.connect(self.close)


# ------------------ ГЛАВНОЕ ОКНО УПРАВЛЕНИЯ (МОДУЛЬ В) ------------------
class ManagementWindow(QWidget):
    def __init__(self, operator_id=1):
        super().__init__()
        self.ui = Ui_Management()
        self.ui.setupUi(self)

        self.operator_id = operator_id
        self.load_operator_data()

        # 1. Инициализация камер
        self.driver_cap = cv2.VideoCapture(0)
        
        if os.path.exists("road_video.mp4"):
            self.road_cap = cv2.VideoCapture("road_video.mp4")
        else:
            self.road_cap = None

        # 2. Таймер обновления кадров (30 мс)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_frames)
        self.timer.start(30)

        # 3. Таймер обратного отсчета смены (9 часов по ПДД)
        self.remaining_seconds = 9 * 3600
        self.countdown_timer = QTimer(self)
        self.countdown_timer.timeout.connect(self.update_countdown)
        self.countdown_timer.start(1000)

        self.current_status = "NORMAL"
        self.current_pulse = 75

        self.log_to_terminal("Система мониторинга запущена. Состояние: НОРМА")
        self.update_status_ui("NORMAL")

        # Привязка кнопки открытия инструкции
        if hasattr(self.ui, 'btn_menu_instruction'):
            self.ui.btn_menu_instruction.clicked.connect(self.open_instruction)

    def open_instruction(self):
        """Открытие окна инструкции"""
        self.instruction_win = InstructionWindow()
        self.instruction_win.show()

    def load_operator_data(self):
        """Загрузка данных оператора из CSV по ID"""
        db_file = "operators_db.csv"
        if os.path.exists(db_file):
            with open(db_file, mode="r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if str(row["id"]) == str(self.operator_id):
                        full_name = f"{row['last_name']} {row['first_name']} {row['middle_name']}"
                        if hasattr(self.ui, 'operatorInfoLabel'):
                            self.ui.operatorInfoLabel.setText(f"Оператор: {full_name} (Возраст: {row['age']})")
                        break

    def update_frames(self):
        """Трансляция видео с веб-камеры водителя и дороги"""
        ret_driver, driver_frame = self.driver_cap.read()
        if ret_driver:
            rgb_driver = cv2.cvtColor(driver_frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_driver.shape
            qt_driver_img = QImage(rgb_driver.data, w, h, ch * w, QImage.Format_RGB888)
            if hasattr(self.ui, 'driverVideoLabel'):
                self.ui.driverVideoLabel.setPixmap(QPixmap.fromImage(qt_driver_img).scaled(
                    self.ui.driverVideoLabel.width(), self.ui.driverVideoLabel.height(), 3
                ))

        if self.road_cap and self.road_cap.isOpened():
            ret_road, road_frame = self.road_cap.read()
            if not ret_road:
                self.road_cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ret_road, road_frame = self.road_cap.read()
            
            if ret_road:
                rgb_road = cv2.cvtColor(road_frame, cv2.COLOR_BGR2RGB)
                hr, wr, chr_val = rgb_road.shape
                qt_road_img = QImage(rgb_road.data, wr, hr, chr_val * wr, QImage.Format_RGB888)
                if hasattr(self.ui, 'roadVideoLabel'):
                    self.ui.roadVideoLabel.setPixmap(QPixmap.fromImage(qt_road_img).scaled(
                        self.ui.roadVideoLabel.width(), self.ui.roadVideoLabel.height(), 3
                    ))

    def update_countdown(self):
        """Обратный отсчет 9 часов"""
        if self.remaining_seconds > 0:
            self.remaining_seconds -= 1
        
        hours = self.remaining_seconds // 3600
        minutes = (self.remaining_seconds % 3600) // 60
        seconds = self.remaining_seconds % 60
        time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        
        if hasattr(self.ui, 'countdownLabel'):
            self.ui.countdownLabel.setText(f"Оставшееся время: {time_str}")

    def log_to_terminal(self, message):
        """Логирование в терминальный блок"""
        if hasattr(self.ui, 'terminalTextBrowser'):
            timestamp = datetime.now().strftime("[%H:%M:%S]")
            self.ui.terminalTextBrowser.append(f"{timestamp} {message}")

    def update_status_ui(self, status):
        """Изменение статусов (Норма / Внимание / Критично)"""
        self.current_status = status
        
        if status == "NORMAL":
            if hasattr(self.ui, 'statusLabel'):
                self.ui.statusLabel.setText("СТАТУС: НОРМА")
                self.ui.statusLabel.setStyleSheet("background-color: green; color: white; font-weight: bold; font-size: 16px;")
            if hasattr(self.ui, 'pulseLabel'):
                self.ui.pulseLabel.setText(f"Пульс: {self.current_pulse} уд/мин (Норма)")

        elif status == "WARNING":
            if hasattr(self.ui, 'statusLabel'):
                self.ui.statusLabel.setText("СТАТУС: ВНИМАНИЕ!")
                self.ui.statusLabel.setStyleSheet("background-color: yellow; color: black; font-weight: bold; font-size: 16px;")
            if hasattr(self.ui, 'pulseLabel'):
                self.ui.pulseLabel.setText(f"Пульс: {self.current_pulse} уд/мин (Внимание!)")
            self.log_to_terminal("ВНИМАНИЕ: Состояние оператора выходит за пределы нормы!")

        elif status == "CRITICAL":
            if hasattr(self.ui, 'statusLabel'):
                self.ui.statusLabel.setText("СТАТУС: КРИТИЧНО!")
                self.ui.statusLabel.setStyleSheet("background-color: red; color: white; font-weight: bold; font-size: 16px;")
            if hasattr(self.ui, 'pulseLabel'):
                self.ui.pulseLabel.setText(f"Пульс: {self.current_pulse} уд/мин (Критично!)")
            self.log_to_terminal("ТРЕВОГА: Критическое состояние! Немедленно остановитесь!")

        self.save_status_to_csv(status)

    def save_status_to_csv(self, status):
        """Сохранение статуса в CSV для удаленного мониторинга"""
        db_file = "operators_db.csv"
        if not os.path.exists(db_file):
            return

        with open(db_file, mode="r", encoding="utf-8") as f:
            rows = list(csv.reader(f))

        if len(rows) > 1:
            header = rows[0]
            if "operator_status" not in header:
                header.append("operator_status")
            status_idx = header.index("operator_status")

            if "current_pulse" not in header:
                header.append("current_pulse")
            pulse_idx = header.index("current_pulse")

            for row in rows[1:]:
                if str(row[0]) == str(self.operator_id):
                    while len(row) < len(header):
                        row.append("")
                    row[status_idx] = status
                    row[pulse_idx] = str(self.current_pulse)

            with open(db_file, mode="w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerows(rows)

    def keyPressEvent(self, event):
        """Эмуляция сценариев с клавиатуры (для защиты проекта)"""
        if event.key() == ord('1'):
            self.current_pulse = 75
            self.update_status_ui("NORMAL")
        elif event.key() == ord('2'):
            self.current_pulse = 52
            self.update_status_ui("WARNING")
        elif event.key() == ord('3'):
            self.current_pulse = 38
            self.update_status_ui("CRITICAL")

    def closeEvent(self, event):
        self.timer.stop()
        self.countdown_timer.stop()
        self.driver_cap.release()
        if self.road_cap:
            self.road_cap.release()
        event.accept()


# ------------------ ОКНО АВТОРИЗАЦИИ ------------------
class AuthWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.ui = Ui_Auth()
        self.ui.setupUi(self)

        self.cap = cv2.VideoCapture(0)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_frame)
        self.timer.start(30)
        
        self.current_frame = None
        self.ui.btn_login.clicked.connect(self.check_auth)

    def update_frame(self):
        ret, frame = self.cap.read()
        if ret:
            self.current_frame = frame
            rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            bytes_per_line = ch * w
            qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format_RGB888)
            self.ui.video_label.setPixmap(QPixmap.fromImage(qt_image).scaled(
                self.ui.video_label.width(), self.ui.video_label.height(), 3
            ))

    def check_auth(self):
        user_id = self.ui.input_id.text().strip()
        if not user_id:
            QMessageBox.warning(self, "Ошибка", "Введите ID!")
            return

        user_found = False
        try:
            with open('operators_db.csv', mode='r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row.get('id') == user_id:
                        user_found = True
                        break
        except FileNotFoundError:
            QMessageBox.warning(self, "Ошибка", "База данных не найдена!")
            return

        if not user_found:
            QMessageBox.warning(self, "Неуспешно", "Оператор не определен. ID не найден.")
            return

        known_image_path = f"operators/ID_{user_id}.jpg"
        if not os.path.exists(known_image_path):
            QMessageBox.warning(self, "Неуспешно", "Фото оператора не найдено в базе!")
            return

        if self.current_frame is None:
            return

        rgb_frame = cv2.cvtColor(self.current_frame, cv2.COLOR_BGR2RGB)
        live_face_encodings = face_recognition.face_encodings(rgb_frame)
        if not live_face_encodings:
            QMessageBox.warning(self, "Неуспешно", "Лицо не обнаружено! Смотрите в камеру.")
            return

        known_image = face_recognition.load_image_file(known_image_path)
        known_face_encodings = face_recognition.face_encodings(known_image)

        if not known_face_encodings:
            QMessageBox.warning(self, "Ошибка", "На фото из базы не найдено лицо.")
            return

        matches = face_recognition.compare_faces([known_face_encodings[0]], live_face_encodings[0], tolerance=0.5)

        if True in matches:
            QMessageBox.information(self, "Успешно", f"Успешно! Оператор определен.\nДобро пожаловать, ID {user_id}")
            self.timer.stop()
            self.cap.release()
            self.close()

            # Открываем главное окно управления (Модуль В)
            self.management_window = ManagementWindow(operator_id=user_id)
            self.management_window.show()
        else:
            QMessageBox.warning(self, "Неуспешно", "Неуспешно! Лицо не совпадает с базой.")

    def closeEvent(self, event):
        self.timer.stop()
        self.cap.release()
        event.accept()


# ------------------ ОКНО РЕГИСТРАЦИИ ------------------
class RegistrationWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.ui = Ui_Registration()
        self.ui.setupUi(self)

        self.cap = cv2.VideoCapture(0)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_frame)
        self.timer.start(30)
        self.current_frame = None

        self.ui.btn_save.clicked.connect(self.save_registration)

    def update_frame(self):
        ret, frame = self.cap.read()
        if ret:
            self.current_frame = frame
            rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            bytes_per_line = ch * w
            qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format_RGB888)
            self.ui.videoLabel.setPixmap(QPixmap.fromImage(qt_image).scaled(
                self.ui.videoLabel.width(), self.ui.videoLabel.height(), 3
            ))

    def save_registration(self):
        last_name = self.ui.input_first_name_2.text().strip()
        first_name = self.ui.input_first_name.text().strip()
        age = self.ui.input_age.text().strip()
        middle_name = self.ui.input_middle_name.text().strip()

        if not last_name or not first_name or not age:
            QMessageBox.warning(self, "Ошибка", "Заполните Фамилию, Имя и Возраст!")
            return

        if self.current_frame is None:
            return

        rgb_frame = cv2.cvtColor(self.current_frame, cv2.COLOR_BGR2RGB)
        face_locations = face_recognition.face_locations(rgb_frame)
        
        if not face_locations:
            QMessageBox.warning(self, "Неуспешно", "Оператор не определен (лицо не видно в кадре).")
            return

        db_file = "operators_db.csv"
        new_id = 1
        file_exists = os.path.exists(db_file)
        
        if file_exists:
            with open(db_file, mode="r", encoding="utf-8") as f:
                reader = list(csv.reader(f))
                if len(reader) > 1:
                    new_id = len(reader)

        os.makedirs("operators", exist_ok=True)
        photo_path = f"operators/ID_{new_id}.jpg"
        cv2.imwrite(photo_path, self.current_frame)

        current_date = datetime.now().strftime("%d-%m-%Y")
        current_time = datetime.now().strftime("%H:%M:%S")
        file_is_empty = not file_exists or os.stat(db_file).st_size == 0

        with open(db_file, mode="a", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            if file_is_empty:
                writer.writerow(["id", "last_name", "first_name", "middle_name", "age", "date", "time", "software_start_time", "drive_duration"])
            
            writer.writerow([new_id, last_name, first_name, middle_name, age, current_date, current_time, current_time, "00:00:00"])

        QMessageBox.information(self, "Успешно", f"Оператор успешно зарегистрирован!\nВаш ID: {new_id}")
        self.timer.stop()
        self.cap.release()
        self.close()

    def closeEvent(self, event):
        self.timer.stop()
        self.cap.release()
        event.accept()


# ------------------ СТАРТОВОЕ ОКНО ------------------
class StartWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.ui = Ui_Form()
        self.ui.setupUi(self)
        
        self.ui.pushButton.clicked.connect(self.open_registration_window)
        self.ui.pushButton_2.clicked.connect(self.open_auth_window)

    def open_auth_window(self):
        self.auth_window = AuthWindow()
        self.auth_window.show()

    def open_registration_window(self):
        self.reg_window = RegistrationWindow()
        self.reg_window.show()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = StartWindow()
    window.show()
    sys.exit(app.exec_())