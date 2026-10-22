import sys
import os
import csv
from datetime import datetime
import cv2
import face_recognition

from PyQt5.QtWidgets import QApplication, QWidget, QMessageBox
from PyQt5.QtCore import QTimer
from PyQt5.QtGui import QImage, QPixmap

# Импортируем скомпилированные интерфейсы
from start_window_ui import Ui_Form
from form_registration_ui import Ui_Form as Ui_Registration
from auth_window_ui import Ui_Form as Ui_Auth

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
            # Меняем video_label на videoLabel, если у тебя в ui так названо
            self.ui.video_label.setPixmap(QPixmap.fromImage(qt_image).scaled(
                self.ui.video_label.width(), self.ui.video_label.height(), 3
            ))

    def check_auth(self):
        user_id = self.ui.input_id.text().strip()
        if not user_id:
            QMessageBox.warning(self, "Ошибка", "Введите ID!")
            return

        # 1. Ищем пользователя в базе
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

        # 2. Проверяем, есть ли сохраненное фото
        known_image_path = f"operators/ID_{user_id}.jpg"
        if not os.path.exists(known_image_path):
            QMessageBox.warning(self, "Неуспешно", "Фото оператора не найдено в базе!")
            return

        if self.current_frame is None:
            return

        # 3. Сравниваем лица
        rgb_frame = cv2.cvtColor(self.current_frame, cv2.COLOR_BGR2RGB)
        
        # Ищем лицо с камеры
        live_face_encodings = face_recognition.face_encodings(rgb_frame)
        if not live_face_encodings:
            QMessageBox.warning(self, "Неуспешно", "Лицо не обнаружено! Смотрите в камеру.")
            return

        # Загружаем фото из базы
        known_image = face_recognition.load_image_file(known_image_path)
        known_face_encodings = face_recognition.face_encodings(known_image)

        if not known_face_encodings:
            QMessageBox.warning(self, "Ошибка", "На фото из базы не найдено лицо.")
            return

        # Сравниваем
        matches = face_recognition.compare_faces([known_face_encodings[0]], live_face_encodings[0], tolerance=0.5)

        if True in matches:
            QMessageBox.information(self, "Успешно", f"Успешно! Оператор определен.\nДобро пожаловать, ID {user_id}")
            self.timer.stop()
            self.cap.release()
            self.close()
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
            # В твоем ui регистрации элемент называется videoLabel (с большой L)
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

        # Проверяем, видит ли камера лицо для регистрации
        rgb_frame = cv2.cvtColor(self.current_frame, cv2.COLOR_BGR2RGB)
        face_locations = face_recognition.face_locations(rgb_frame)
        
        if not face_locations:
            QMessageBox.warning(self, "Неуспешно", "Оператор не определен (лицо не видно в кадре).")
            return

        # Сохраняем в CSV
        db_file = "operators_db.csv"
        new_id = 1
        file_exists = os.path.exists(db_file)
        
        if file_exists:
            with open(db_file, mode="r", encoding="utf-8") as f:
                reader = list(csv.reader(f))
                if len(reader) > 1:
                    new_id = len(reader)

        # Сохраняем фото
        os.makedirs("operators", exist_ok=True)
        photo_path = f"operators/ID_{new_id}.jpg"
        cv2.imwrite(photo_path, self.current_frame)

        # Запись в базу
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