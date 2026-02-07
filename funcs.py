import os
import os.path
import openpyxl
import requests
from datetime import datetime, timedelta
from typing import Optional, Union, Any
from dotenv import load_dotenv
from sqlite3 import connect
from pytz import timezone
from io import BytesIO
from enum import Enum
from vars import *

import googleapiclient
from google.oauth2 import service_account
from googleapiclient.discovery import build

# Database
conn = connect('Database.db', check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""CREATE TABLE IF NOT EXISTS chats(
    chat_id BIGINT PRIMARY KEY);
""")  # (chat_id) chats

cursor.execute("""CREATE TABLE IF NOT EXISTS updates(
    chat_id BIGINT NOT NULL,
    tracked_name VARCHAR(32) NOT NULL,
    tracked_type VARCHAR(15) NOT NULL);
""")  # (chat_id, tracked_name, tracked_type) updates
conn.commit()


def log(text: Any) -> None:
    print(f'[{time_now("%Y-%m-%d %H:%M:%S")}] [INFO]: {text}', flush=True)


def close() -> None:
    cursor.close()
    conn.close()
    log('Database cursor and connection is closed.')


def time_now(strftime: str = None, location: str = 'Europe/Moscow') -> Union[datetime, str]:
    date = datetime.now(timezone(location))
    if strftime is None:
        return date
    return date.strftime(strftime)


# Enums
class TrackedType(Enum):
    cab = 'Кабинет'
    group = 'Группа'
    prepod = 'Преподаватель'


class NotifsInfo:
    def __init__(self, data: tuple):
        self.chat_id: int = data[0]
        self.tracked_name: str = data[1]
        self.tracked_type: TrackedType = TrackedType(data[2])


class Corpus:
    first = 1
    second = 2


# База данных
def save_chat_id(chat_id: int) -> None:
    cursor.execute(f"SELECT chat_id FROM chats WHERE chat_id={chat_id}")
    if cursor.fetchone():
        return
    cursor.execute(f"INSERT INTO chats VALUES({chat_id})")
    conn.commit()


def save_notifs(chat_id: int, name: str, type: TrackedType) -> None:  # (chat_id, tracked_name, tracked_type) updates
    """Сохраняем уведомления в чате"""
    cursor.execute(f"INSERT INTO updates VALUES({chat_id}, ?, '{type.value}')", (name.lower(),))
    conn.commit()


def del_notifs(chat_id: int, name: str) -> None:
    """Удаляем уведомления в чате"""
    cursor.execute(f"DELETE FROM updates WHERE chat_id={chat_id} AND tracked_name=?", (name.lower(),))
    conn.commit()


def get_notifs(chat_id: int, name: str = None) -> Optional[Union[NotifsInfo, list[NotifsInfo]]]:
    """Получаем уведомления в чате"""
    if name:
        cursor.execute(f"SELECT * FROM updates WHERE chat_id={chat_id} AND tracked_name=?", (name.lower(),))
        row = cursor.fetchone()
        if row:
            return NotifsInfo(row)
    else:
        cursor.execute(f"SELECT * FROM updates WHERE chat_id={chat_id}")
        return list(map(NotifsInfo, cursor.fetchall()))


def get_all_notifs() -> list[NotifsInfo]:
    """Получаем все уведомления со всех чатов"""
    cursor.execute(f"SELECT * FROM updates")
    return list(map(NotifsInfo, cursor.fetchall()))


# Работа с таблицами
def authenticate_google_drive_with_service_account():
    SCOPES = ['https://www.googleapis.com/auth/drive.readonly']
    creds = service_account.Credentials.from_service_account_file('credentials.json', scopes=SCOPES)
    service = build('drive', 'v3', credentials=creds)
    return service


def list_files_in_folder(service, folder_id: str):
    query = f"'{folder_id}' in parents"
    results = service.files().list(q=query).execute()
    items = results.get('files', [])
    return [f'https://docs.google.com/spreadsheets/d/{item["id"]}/export?format=xlsx' for item in items]


def get_valid_date(workbook: openpyxl.Workbook):
    """Так как эта тупая пизда дарья генадьевна вместо даты
    ставит "а" или "х" приходится проверять это на валидность."""
    for c in couples:
        try:
            sheet = workbook[c]  # чекаем есть ли такой лист
        except:
            continue
        for i in workbook[c]:
            if isinstance(i[0].value, datetime):
                return i[0].value.strftime('%d.%m')
            else:
                break


def get_workbook(date: str, corpus: Corpus = None) -> tuple[openpyxl.Workbook, str]:
    """Возвращаем таблицу excel"""
    # Переменные зависящие от корпуса
    if corpus == Corpus.first:
        cache_check = excel_cache1
        path = archives_path1 + date + '.xlsx'
        urls = (url1, url2)
    else:
        cache_check = excel_cache2
        path = archives_path2 + date + '.xlsx'

        folder_id = '1bdHCozxsjzy7BVd76sBTTK_ckhZ78wbo'
        service = authenticate_google_drive_with_service_account()
        urls = list_files_in_folder(service, folder_id)

    # Возвращаем из кеша
    if cache_check.get(date) and cache_check[date][1] and cache_check[date][1] + timedelta(minutes=1) > time_now():
        return cache_check[date][0], date

    elif os.path.exists(path):
        workbook = openpyxl.load_workbook(path)
        excel_cache1[date] = (workbook, None)
        return workbook, date

    else:
        # парсим
        response = requests.get(urls[0])
        workbook = openpyxl.load_workbook(BytesIO(response.content))

        # дата
        date_new = get_valid_date(workbook)
        if date == date_new:
            if corpus == Corpus.first:
                excel_cache1[date_new] = (workbook, time_now())
            else:
                excel_cache2[date_new] = (workbook, time_now())

        else:  # если дата неверная
            if len(urls) > 1:
                response = requests.get(urls[1])
                workbook = openpyxl.load_workbook(BytesIO(response.content))

                date_new = get_valid_date(workbook)
                if date == date_new:
                    if corpus == Corpus.first:
                        excel_cache1[date_new] = (workbook, time_now())
                    else:
                        excel_cache2[date_new] = (workbook, time_now())

        return workbook, date_new


class CoupleInfo:
    """Информация про ячейки из таблицы"""

    def __init__(self, data: tuple):
        self.cab: str = data[0]
        self.group: str = data[1]
        self.prepod: str = data[2]


def get_tables(workbook: openpyxl.Workbook) -> dict[str, list[CoupleInfo]]:
    """Расписание пар

    return {
        "Пара 1": [
            CoupleInfo(),
        ],
    }
    """
    return_dict = {c: [] for c in couples}
    for c in couples:
        try:
            sheet = workbook[c]  # чекаем есть ли такой лист
        except:
            continue

        for row in workbook[c]:
            if row[0].value and row[1].value and row[2].value:
                cab = row[0].value
                if isinstance(cab, float):
                    cab = int(cab)
                elif isinstance(cab, datetime):
                    continue
                return_dict[c].append(CoupleInfo((str(cab).strip(), row[1].value.strip(), ' '.join(row[2].value.strip().split()))))

            if len(row) > 3:
                if row[3].value and row[4].value and row[5].value:
                    cab = row[3].value
                    if isinstance(cab, float):
                        cab = int(cab)
                    elif isinstance(cab, datetime):
                        continue
                    return_dict[c].append(CoupleInfo((str(cab).strip(), row[4].value.strip(), ' '.join(row[5].value.strip().split()))))

    # делаем ' '.join(.strip().split()) потому что заполняющая таблицу хуесосина
    return return_dict


def get_user_couples(workbook: openpyxl.Workbook, name: str, tracked_type: TrackedType) -> list[str]:
    """Возвращаем список пар по названию и в зависимости от типа"""
    user_couples = []
    combined_couples = []
    tables = get_tables(workbook)

    for c in couples:  # Перебираем пары, c = 'Пары 1'
        for i in tables[c]:  # Перебираем строки, i = CoupleInfo
            can_join = False
            if tracked_type == TrackedType.cab:
                can_join = name == i.cab.lower()
            elif tracked_type == TrackedType.group:
                can_join = name in i.group.lower()
            else:
                can_join = name in i.prepod.lower()

            if can_join:

                # Кабинет
                if tracked_type == TrackedType.cab:
                    if c in combined_couples:  # Совмещёнка
                        split = user_couples[-1].split('\n')
                        user_couples[-1] = f'{split[0]}\n{split[1]}, {i.group}\n{split[2]}'
                    else:
                        user_couples.append(f'*— {c}*\nГруппа: {i.group}\nПреподаватель: {i.prepod}')
                        combined_couples.append(c)

                # Группа
                elif tracked_type == TrackedType.group:
                    user_couples.append(f'*— {c}*\nКабинет: {i.cab}\nПреподаватель: {i.prepod}')
                    combined_couples.append(i.prepod)

                # Препод
                else:
                    if c in combined_couples:  # Совмещёнка
                        split = user_couples[-1].split('\n')
                        if i.cab in split[1]:  # Если в том же кабинете
                            user_couples[-1] = f'{split[0]}\n{split[1]}\n{split[2]}, {i.group}'
                        else:
                            user_couples[-1] = f'{split[0]}\n{split[1]}, {i.cab}\n{split[2]}, {i.group}'
                    else:
                        user_couples.append(f'*— {c}*\nКабинет: {i.cab}\nГруппа: {i.group}')
                        combined_couples.append(c)

        # Группа, совмещёнка
        if tracked_type == TrackedType.group:
            for i in tables[c]:
                if name in i.group.lower():
                    continue
                if i.prepod in combined_couples:
                    for g in user_couples:
                        if i.prepod in g and c in g:  # если пара и препод есть в тексте
                            user_couples[user_couples.index(g)] = f'{user_couples[user_couples.index(g)]}\nСовмещёнка: {i.group} ({i.cab} каб.)'
                            break

    return user_couples


def get_tracked_type(name: str) -> TrackedType:
    """Какой тип отслеживаем"""
    if name.lower() in cabs:
        return TrackedType.cab
    if '-' in name:
        return TrackedType.group
    return TrackedType.prepod
