import os
import telebot
from threading import Thread
from atexit import register
from telebot import types
from time import sleep
from funcs import *

bot = telebot.TeleBot()


@bot.message_handler(commands=['stats'])
def stats(message: types.Message):
    # Анти спам
    if stop_spam.get(message.chat.id):
        if stop_spam[message.chat.id] + timedelta(seconds=1) > time_now():
            return
    stop_spam[message.chat.id] = time_now()

    date = time_now('%d.%m')
    workbook, date_new = get_workbook(date, Corpus.first)
    tables = get_tables(workbook)

    all_groups, all_prepods = set(), set()
    most_couples = {1: {}, 2: {}, 3: {}}
    cache_shit = []

    for c in couples:
        cache_shit = ['Чемпионат', 'Защита']
        for i in tables[c]:
            if ',' in i.group:
                combined_groups = i.group.split(',')
                for group in combined_groups:
                    all_groups.add(group)
                    if group not in cache_shit:
                        if most_couples[1].get(group):
                            most_couples[1][group] += 1
                        else:
                            most_couples[1][group] = 1
                cache_shit.append(i.group)
            else:
                all_groups.add(i.group)
            all_prepods.add(i.prepod)

            if i.group not in cache_shit:
                if most_couples[1].get(i.group):
                    most_couples[1][i.group] += 1
                else:
                    most_couples[1][i.group] = 1

            if i.prepod not in cache_shit:
                if most_couples[2].get(i.prepod):
                    most_couples[2][i.prepod] += 1
                else:
                    most_couples[2][i.prepod] = 1

            if i.cab not in cache_shit:
                if most_couples[3].get(i.cab):
                    most_couples[3][i.cab] += 1
                else:
                    most_couples[3][i.cab] = 1

            cache_shit.append(i.prepod)
            cache_shit.append(i.cab)
            cache_shit.append(i.group)

    most_couples_group = sorted(most_couples[1].items(), key=lambda x: x[1])[-1]
    most_couples_prepod = sorted(most_couples[2].items(), key=lambda x: x[1])[-1]
    most_couples_cab = sorted(most_couples[3].items(), key=lambda x: x[1])[-1]

    bot.send_message(message.chat.id,
                     f'*СТАТИСТИКА ПО 1 КОРПУСУ на {date_new}:*\n'
                     f'Всего групп: {len(all_groups)}\n'
                     f'Всего преподавателей: {len(all_prepods)}\n\n'
                     f'Больше всех пар:\n'
                     f'У группы: {most_couples_group[0]}, {most_couples_group[1]} пар\n'
                     f'У преподавателя: {most_couples_prepod[0]}, {most_couples_prepod[1]} пар\n'
                     f'У кабинета: {most_couples_cab[0]}, {most_couples_cab[1]} пар\n\n'
                     f'Всего человек было в корпусе: ~{len(all_groups) * 20 + len(prepods)}',
                     parse_mode='MARKDOWN')


@bot.message_handler(commands=['link'])
def link(message: types.Message):
    # Анти спам
    if stop_spam.get(message.chat.id):
        if stop_spam[message.chat.id] + timedelta(seconds=1) > time_now():
            return
    stop_spam[message.chat.id] = time_now()

    bot.send_message(message.chat.id,
                     'Ссылка на планшетку:\nhttps://drive.google.com/drive/folders/1kUYiSAafghhYR0ARyXwPW1HZPpHcFIag')


@bot.message_handler(commands=['help'])
def help(message: types.Message):
    # Анти спам
    if stop_spam.get(message.chat.id):
        if stop_spam[message.chat.id] + timedelta(seconds=1) > time_now():
            return
    stop_spam[message.chat.id] = time_now()

    text = """
*— Поиск по планшетке:*
Выдаёт самую актуальную информацию, обновление раз в минуту
`пары {группа / кабинет / преподаватель} на {день.месяц / сегодня / завтра}`
*Примеры:*
пары ИС-11 на сегодня
пары 323 на завтра
пары Смолянинова на 14.01

*— Уведомления об изменениях в планшетке:*
Чтобы получать уведомления, необходимо подписаться!
`подписки`
`подписаться {группа / кабинет / преподаватель}`
`отписаться {группа / кабинет / преподаватель}`
*Примеры:*
подписки
подписаться ИС-11
отписаться 323

*— Архивные планшетки:*
Ежедневно в 20:00 планшетка сохраняется на сервер
Вы можете просмотреть архивные планшетки указывая дату
Самая ранняя дата:
14.01 - 1 корпус
22.01 - 2 корпус
"""
    bot.send_message(message.chat.id, text=text, parse_mode='MARKDOWN')


@bot.message_handler(commands=['start'])
def start(message: types.Message):
    # Анти спам
    if stop_spam.get(message.chat.id):
        if stop_spam[message.chat.id] + timedelta(seconds=1) > time_now():
            return
    stop_spam[message.chat.id] = time_now()

    save_chat_id(message.chat.id)

    bot.send_message(message.chat.id,
                     '*Особенности бота:*\n- Отслеживание пар по группам, кабинетам, преподавателям\n- Отображение совмещёнки\n'
                     '- Уведомления об изменениях\n- Архивация планшеток\n- Работает в двух корпусах\n\nКак подписаться на уведомления об изменениях: /help',
                     parse_mode='MARKDOWN')

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.add('Кабинет', 'Группа', 'Преподаватель')

    msg = bot.send_message(message.chat.id, 'Выберите отслеживаемый тип', reply_markup=markup)
    bot.register_next_step_handler(msg, tracked_type_register)


def tracked_type_register(message: types.Message):
    try:
        name = TrackedType(message.text)
    except:
        bot.send_message(message.chat.id, '❗️ Нет данного варианта ответа.')
        return start(message)

    if name == TrackedType.cab:
        msg = bot.send_message(message.chat.id, 'Напишите номер кабинета')
    elif name == TrackedType.group:
        msg = bot.send_message(message.chat.id, 'Напишите название группы')
    elif name == TrackedType.prepod:
        msg = bot.send_message(message.chat.id, 'Напишите фамилию преподавателя')

    bot.register_next_step_handler(msg, tracked_name_register)


def tracked_name_register(message: types.Message):
    tracked_name = message.text[:32]
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    button0, button1 = types.KeyboardButton(f'Пары {tracked_name} на сегодня'), types.KeyboardButton(f'Пары {tracked_name} на завтра')
    markup.row_width = 1
    markup.add(button0, button1)
    bot.send_message(message.chat.id, f'Выбрано: {tracked_name}', reply_markup=markup)


def do_admin_staff(message: telebot.types.Message):
    split = message.text.split(' ')

    if 'help' in split[1]:
        bot.send_message(message.chat.id,
                         'sudo help\nsudo restart\nsudo stats\n')

    elif 'restart' in split[1]:
        bot.send_message(message.chat.id, 'Restart.')
        os.system('systemctl restart plansbot')

    elif 'stats' in split[1]:
        cursor.execute("SELECT COUNT(*) FROM chats")
        bot.send_message(message.chat.id, str(cursor.fetchone()[0]))
        os.system('journalctl -u plansbot --since today > /var/plansbot/log.txt')
        with open('/var/plansbot/log.txt') as file:
            bot.send_document(message.chat.id, file)
        os.system('rm /var/plansbot/log.txt')

    # elif 'send' in split[1]:
    #     bot.send_message(message.chat.id, 'Start sending messages...')
    #     cursor.execute("SELECT * FROM chats")
    #     row = cursor.fetchall()
    #     messages = 0
    #     for chat_id in row:
    #         try:
    #             bot.send_message(chat_id, message.text[10:], parse_mode='MARKDOWN')
    #         except:
    #             pass
    #         else:
    #             messages += 1
    #             sleep(2)
    #     bot.send_message(message.chat.id, f'Successfully sended {messages} messages.')


@bot.message_handler()
def doing(message: telebot.types.Message):
    if not message.text:
        return
    split = message.text.split(' ')

    # АДМИН КОМАНДЫ
    if message.chat.id == 1619081102 and 'sudo' in split[0]:
        return do_admin_staff(message)

    if 'пары' in split[0].lower() and len(split) == 4:
        # Анти спам
        if stop_spam.get(message.chat.id):
            if stop_spam[message.chat.id] + timedelta(seconds=1) > time_now():
                return
        stop_spam[message.chat.id] = time_now()

        try:
            # Находим дату
            name, date = split[1], split[3]
            if date == 'сегодня':
                date = time_now('%d.%m')
            elif date == 'завтра':
                date = time_now() + timedelta(days=1)
                if date.weekday() == 6:
                    date = time_now() + timedelta(days=2)
                date = date.strftime('%d.%m')
            else:
                try:
                    test = datetime.strptime(date, '%d.%m')
                except:
                    return

            # Находим тип и таблицу на дату
            corpus = 1
            tracked_type = get_tracked_type(name)
            workbook, date_new = get_workbook(date, Corpus.first)
            if date_new != date:
                corpus = 2
                workbook, date_new = get_workbook(date, Corpus.second)
                if date_new != date:
                    return bot.send_message(message.chat.id, f'Не удалось найти планшетку на {date}')

            user_couples = get_user_couples(workbook, name.lower(), tracked_type)

            # Арфография с большими/маленькими буквами
            if tracked_type == TrackedType.group:
                name = name.upper()
            elif tracked_type == TrackedType.prepod:
                name = name.capitalize()
            else:
                name = name.lower()

            if user_couples:
                # Первый корпус
                text = '\n\n'.join(user_couples)
                bot.send_message(message.chat.id, f'*Пары {name} на {date_new} (1 корпус):*\n{text}',
                                 parse_mode='MARKDOWN')

                if corpus == 1:  # Второй корпус
                    workbook, date_new = get_workbook(date, Corpus.second)
                    if date_new == date:
                        user_couples = get_user_couples(workbook, name.lower(), tracked_type)
                        if user_couples:
                            text = '\n\n'.join(user_couples)
                            bot.send_message(message.chat.id, f'*Пары {name} на {date_new} (2 корпус):*\n{text}',
                                             parse_mode='MARKDOWN')

            else:  # если не нашли пары в корпусе
                if corpus == 2:
                    # Проверяем на правильность напсиания
                    if name.lower() not in groups and name.lower() not in prepods and name.lower() not in cabs:
                        return bot.send_message(message.chat.id,
                                                f'❗️ Не удалось найти "{name}", проверьте правильность написания.')
                    return bot.send_message(message.chat.id, f'Пары {name} на {date} не найдены.')

                # Значит чекаем второй корпус
                workbook, date_new = get_workbook(date, Corpus.second)
                if date_new != date:
                    return bot.send_message(message.chat.id, f'Не удалось найти планшетку на {date}')

                user_couples = get_user_couples(workbook, name.lower(), tracked_type)
                if user_couples:
                    text = '\n\n'.join(user_couples)
                    bot.send_message(message.chat.id, f'*Пары {name} на {date_new} (2 корпус):*\n{text}',
                                     parse_mode='MARKDOWN')
                else:
                    # Проверяем на правильность напсиания
                    if name.lower() not in groups and name.lower() not in prepods and name.lower() not in cabs:
                        return bot.send_message(message.chat.id,
                                                f'❗️ Не удалось найти "{name}", проверьте правильность написания.')
                    bot.send_message(message.chat.id, f'Пары {name} на {date} не найдены.')

            log(f'{name}, {date}, {message.from_user.username} - "{message.from_user.first_name}"')
            save_chat_id(message.chat.id)

        except Exception as err:
            log(f'{err}, {message.text}')
            return bot.send_message(message.chat.id,
                                    f'⚠️ Что-то пошло не так!\nОшибка: {err}\nОбратитесь к разработчику @Yarovich '
                                    f'или, если ошибка в файле планшетки, в 202 к Дарьей Геннадьевне')

    elif 'подписаться' in split[0].lower() and len(split) == 2:
        # Анти спам
        if stop_spam.get(message.chat.id):
            if stop_spam[message.chat.id] + timedelta(seconds=1) > time_now():
                return
        stop_spam[message.chat.id] = time_now()

        try:
            name = split[1]

            if name.lower() not in groups and name.lower() not in prepods and name.lower() not in cabs:
                return bot.send_message(message.chat.id,
                                        f'❗️ Не удалось найти "{name}", проверьте правильность написания.')

            tracked_type = get_tracked_type(name)
            if get_notifs(message.chat.id, name):
                return bot.send_message(message.chat.id, f'❗️ Вы уже подписаны на {name}')
            if len(get_notifs(message.chat.id)) == 10:
                return bot.send_message(message.chat.id, f'❗️ Вы достигли лимита в 10 подписок')
            save_notifs(message.chat.id, name, tracked_type)

            if tracked_type == TrackedType.cab:
                bot.send_message(message.chat.id,
                                 f'✅ Вы подписались на уведомления об изменениях в планшетке кабинета {name}')
            elif tracked_type == TrackedType.group:
                bot.send_message(message.chat.id,
                                 f'✅ Вы подписались на уведомления об изменениях в планшетке группы {name}')
            elif tracked_type == TrackedType.prepod:
                bot.send_message(message.chat.id,
                                 f'✅ Вы подписались на уведомления об изменениях в планшетке преподавателя {name}')
            save_chat_id(message.chat.id)

        except Exception as err:
            log(f'{err}, {message.text}')
            return bot.send_message(message.chat.id,
                                    f'⚠️ Что-то пошло не так!\nОшибка: {err}\nОбратитесь к разработчику @Yarovich')

    elif 'отписаться' in split[0].lower() and len(split) == 2:
        # Анти спам
        if stop_spam.get(message.chat.id):
            if stop_spam[message.chat.id] + timedelta(seconds=1) > time_now():
                return
        stop_spam[message.chat.id] = time_now()

        try:
            name = split[1]

            if name.lower() not in groups and name.lower() not in prepods and name.lower() not in cabs:
                return bot.send_message(message.chat.id,
                                        f'❗️ Не удалось найти "{name}", проверьте правильность написания.')

            tracked_type = get_tracked_type(name)
            if get_notifs(message.chat.id, name) is None:
                return bot.send_message(message.chat.id, f'❗️ Вы не подписаны на {name}')
            del_notifs(message.chat.id, name)

            if tracked_type == TrackedType.cab:
                bot.send_message(message.chat.id, f'✅ Вы отписались от уведомлений кабинета {name}')
            elif tracked_type == TrackedType.group:
                bot.send_message(message.chat.id, f'✅ Вы отписались от уведомлений группы {name}')
            elif tracked_type == TrackedType.prepod:
                bot.send_message(message.chat.id, f'✅ Вы отписались от уведомлений преподавателя {name}')
            save_chat_id(message.chat.id)

        except Exception as err:
            log(f'{err}, {message.text}')
            return bot.send_message(message.chat.id,
                                    f'⚠️ Что-то пошло не так!\nОшибка: {err}\nОбратитесь к разработчику @Yarovich')

    elif 'подписки' in split[0].lower() and len(split) == 1:
        # Анти спам
        if stop_spam.get(message.chat.id):
            if stop_spam[message.chat.id] + timedelta(seconds=1) > time_now():
                return
        stop_spam[message.chat.id] = time_now()

        try:
            text = []
            for notify in get_notifs(message.chat.id):
                text.append(f'{len(text) + 1}. {notify.tracked_type.value} {notify.tracked_name}')
            if not text:
                return bot.send_message(message.chat.id, f'*Ваши подписки:*\nПусто.', parse_mode='MARKDOWN')
            text = '\n'.join(text)
            bot.send_message(message.chat.id, f'*Ваши подписки:*\n{text}', parse_mode='MARKDOWN')
        except Exception as err:
            log(f'{err}, {message.text}')
            return bot.send_message(message.chat.id,
                                    f'⚠️ Что-то пошло не так!\nОшибка: {err}\nОбратитесь к разработчику @Yarovich')


def check_updates():
    while True:
        try:
            # Обновляем кэщ
            tomorrow = time_now() + timedelta(days=1)
            if tomorrow.weekday() == 6:
                tomorrow = time_now() + timedelta(days=2)
            tomorrow = tomorrow.strftime('%d.%m')
            tomorrow_workbook, tomorrow_date_new = get_workbook(tomorrow, Corpus.first)

            # Скачивание планшетки корпуса 1
            now: str = time_now('%d.%m')
            today_workbook1, today_date_new1 = get_workbook(now, Corpus.first)
            if today_date_new1 == now and time_now().hour == 20:
                if not os.path.exists(archives_path1 + now + '.xlsx'):
                    today_workbook1.save(archives_path1 + now + '.xlsx')
                    bot.send_message(1619081102, f'✅ Планшетка {now} корпуса 1 сохранена.')

            # Скачивание планшетки корпуса 2
            today_workbook2, today_date_new2 = get_workbook(now, Corpus.second)
            if today_date_new2 == now and time_now().hour >= 20:
                if not os.path.exists(archives_path2 + now + '.xlsx'):
                    today_workbook2.save(archives_path2 + now + '.xlsx')
                    bot.send_message(1619081102, f'✅ Планшетка {now} корпуса 2 сохранена.')

            if time_now().hour < 20:
                # Проверяем на изменения в корпусе 1
                global previous_workbook1
                if previous_workbook1 and previous_workbook1[1] == now:
                    for notify in get_all_notifs():
                        previous_user_couples = get_user_couples(previous_workbook1[0], notify.tracked_name,
                                                                 notify.tracked_type)
                        now_user_couples = get_user_couples(today_workbook1, notify.tracked_name, notify.tracked_type)
                        if previous_user_couples != now_user_couples:
                            if len(previous_user_couples) > len(now_user_couples):
                                difference = list(set(previous_user_couples) - set(now_user_couples))
                            else:
                                difference = list(set(now_user_couples) - set(previous_user_couples))
                            for i in difference:
                                if time_now().hour != 0:
                                    if notify.tracked_type == TrackedType.group:
                                        name = notify.tracked_name.upper()
                                    elif notify.tracked_type == TrackedType.prepod:
                                        name = notify.tracked_name.capitalize()
                                    else:
                                        name = notify.tracked_name
                                    bot.send_message(notify.chat_id, f'🔔 *Изменения в {name} (1 корпус):*\n{i}',
                                                     parse_mode='MARKDOWN')
                previous_workbook1 = today_workbook1, today_date_new1

                # Проверяем на изменения в корпусе 2
                global previous_workbook2
                if previous_workbook2 and previous_workbook2[1] == now:
                    for notify in get_all_notifs():
                        previous_user_couples = get_user_couples(previous_workbook2[0], notify.tracked_name,
                                                                 notify.tracked_type)
                        now_user_couples = get_user_couples(today_workbook2, notify.tracked_name, notify.tracked_type)
                        if previous_user_couples != now_user_couples:
                            if len(previous_user_couples) > len(now_user_couples):
                                difference = list(set(previous_user_couples) - set(now_user_couples))
                            else:
                                difference = list(set(now_user_couples) - set(previous_user_couples))
                            for i in difference:
                                if time_now().hour != 0:
                                    if notify.tracked_type == TrackedType.group:
                                        name = notify.tracked_name.upper()
                                    elif notify.tracked_type == TrackedType.prepod:
                                        name = notify.tracked_name.capitalize()
                                    else:
                                        name = notify.tracked_name
                                    bot.send_message(notify.chat_id, f'🔔 *Изменения в {name} (2 корпус):*\n{i}',
                                                     parse_mode='MARKDOWN')
                previous_workbook2 = today_workbook2, today_date_new2

        except Exception as err:
            log(f'check_updates error: {err}')
            bot.send_message(1619081102, f'⚠️ check_updates error: {err}')
        sleep(60)


thread = Thread(target=check_updates)
thread.daemon = True
thread.start()

register(close)
bot.infinity_polling()
