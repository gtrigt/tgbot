"""All user-facing message texts for USCHOOL bots."""

import html

from core.constants import OLYMP_TARIFF_BASIC, OLYMP_TARIFF_PRO, SITE_URL


def _esc(value: object) -> str:
    return html.escape(str(value), quote=False)


def start_unverified() -> str:
    return (
        "Привет, друг! 😁\n\n"
        "<b>USCHOOL - школа, где ты можешь найти все необходимое для успешного написания ОГЭ, ЕГЭ, Олимпиад</b>\n\n"
        "<i>Для получения материалов (ой как много материалов) и продолжения работы с ботом подпишись на наш основной канал 👇</i>"
    )


def subscription_failed() -> str:
    return (
        "❌ Ты ещё не подписан на канал!\n\n"
        "Пожалуйста, подпишись на USCHOOL English\n\n"
        "После подписки нажми кнопку 'Я подписан!' ещё раз."
    )


def subscription_bot_not_admin(channel_label: str) -> str:
    return (
        f"❌ Ошибка: Бот не является администратором канала {channel_label}\n\n"
        "Пожалуйста, добавьте бота в администраторы канала для проверки подписки.\n\n"
        "Как добавить бота в администраторы:\n"
        "1. Откройте канал\n"
        "2. Настройки → Администраторы\n"
        "3. Добавить администратора → выберите бота"
    )


def main_menu(first_name: str) -> str:
    # The name comes from the user's profile and may contain < or &.
    name = _esc(first_name or "друг")
    return (
        f"What's up, {name}? \n\n"
        "Здесь ты можешь:\n"
        "<i>👉🏻 посмотреть отзывы о нашей ответственной и качественной работе 🫶</i>\n\n"
        "<i>👉🏻 получить качественные материалы для изучения языка 📝</i>\n\n"
        "<i>👉🏻 записаться на занятия и начать свой путь в лучшие вузы РФ 🏆</i>\n\n"
        "Ну чего же ты ждешь? Выбирай 👇"
    )


def reviews_page() -> str:
    return (
        "Здесь ты можешь прочитать отзывы о нашей работе👇\n\n"
        "И сразу, вдохновившись ими, записаться на бесплатное занятие! ❤️"
    )


def ask_question_page() -> str:
    return (
        f"Мы разместили ответы на самые частые вопросы на нашем <b><a href=\"{SITE_URL}\">сайте</a></b> 👈\n\n"
        "Если же вы не смогли найти свой вопрос, <b>нажмите на кнопку ниже</b> и напишите свой вопрос!\n"
        "<i>Мы свяжемся с вами в течение получаса ✏️</i>"
    )


def ask_question_prompt() -> str:
    return (
        "Напишите ваш вопрос одним сообщением в этот чат.\n\n"
        "<i>Мы свяжемся с вами в течение получаса ✏️</i>"
    )


def ask_question_thanks() -> str:
    return "Спасибо! Мы получили ваш вопрос и свяжемся с вами в течение получаса ✏️"


def admin_question_message(
    *,
    user_id: int,
    username: str,
    first_name: str,
    last_name: str,
    language: str,
    question_text: str,
    profile_hint: str,
) -> str:
    return (
        "❓ <b>НОВЫЙ ВОПРОС ОТ ПОЛЬЗОВАТЕЛЯ</b>\n\n"
        f"<b>User ID:</b> <code>{user_id}</code>\n"
        f"<b>Username:</b> {_esc(username)}\n"
        f"<b>Имя:</b> {_esc(first_name)}\n"
        f"<b>Фамилия:</b> {_esc(last_name)}\n"
        f"<b>Язык:</b> {_esc(language)}\n\n"
        f"<b>Вопрос:</b>\n{_esc(question_text)}\n\n"
        f"<i>Профиль:</i> {_esc(profile_hint)}"
    )


def lessons_page() -> str:
    return (
        "<b>Наши уроки создаются с упором на лучший результат 🚀</b>\n\n"
        "Забудь про нудные занятия, ощущение неэффективности и скуку. "
        "<i>Ты привык к тому, что подготовка к экзаменам - это лишь нарешивание заданий,</i> "
        "но в <b><i>USCHOOL</i></b> мы:\n\n"
        "- проводим интерактивные занятия, где каждый имеет шанс проявить себя  🙌🏻\n\n"
        "- готовим интересные материалы по которым НЕ скучно заниматься 📝\n\n"
        "- предоставляем доступ к авторской теории, составленной до мельчайших подробностей 📚\n\n"
        "- 24/7 отвечаем на твои вопросы и помогаем наверстать и лучше понять темы 🧑‍🏫\n\n"
        "<b>Кстати, это все мы показываем и рассказываем на бесплатной консультации </b>👇"
    )


def free_consultation_page() -> str:
    return (
        "<b>Сколько стоят занятия? Как записаться? В какое время и как часто проходят уроки?</b>\n\n"
        "Мы понимаем - <i>у вас много вопросов</i>. Специально для этого у нас доступна <b>бесплатная консультация</b>, где:\n\n"
        "<i>→ мы пообщаемся в дружеской атмосфере и обсудим все ваши вопросы 🤔\n\n"
        "→ порешаем интересные задания и оценим ваш уровень 😉\n\n"
        "→ расскажем о всех плюшках и бонусах 🌟\n\n"
        "→ распределим в группу с нашими самыми лучшими учениками 🥇</i>\n\n"
        "И, еще раз, мы с тобой ради результата, не денег\n"
        "Никаких продаж, помни это!\n\n"
        "<b>Выбирай свободное время 👇</b>"
    )


def about_page() -> str:
    return (
        "<b>НЕ ОЧЕРЕДНАЯ ОНЛАЙН-ШКОЛА</b> ❌\n\n"
        "Об этом трубит каждый, кому не лень, но мы не будем говорить, мы покажем:\n\n"
        "- никаких групп по 50 человек, <i>мы фокусируемся на результате</i>, поэтому в самом начале нашего пути вы проходите <b>тестирование</b>, после которого мы определяем вас в <i>персональную группу от 3 до 7 человек под ваш уровень!</i> 🏠\n\n"
        "- у нас нет <i>неопытных кураторов и долгих ответов в течение нескольких дней</i>. Для разбора вашего вопроса с вами <b>ЛИЧНО</b> связывается учитель и, основываясь на ваших знаниях, объясняет темы, с которыми у вас возникают трудности 🧑‍🏫\n\n"
        "- вы не стоите на месте и <b>САМИ</b> видите прогресс. Каждый месяц вы имеете право написать тест и перейти на уровень выше в <i>более сильную группу</i> 😉\n\n"
        "<b>Как проходят наши занятия? 😲</b>\n\n"
        "Мы работаем онлайн, в группах от <b>3 до 7 человек</b>. Группы формируем по уровню - можешь прийти как с А1, так и с В1📚\n\n"
        "Занятие длится 1-1.5 часа и проходит на интерактивной доске — мы создаем материалы так, чтобы <b>максимально разнообразить процесс обучения</b> 😇\n\n"
        "После каждого занятия вы получаете <b>конспект</b>, а также <b>домашнее задание</b>, специально подготовленное под ваши нужды 📝\n\n"
        "<b>БОЛЕЕ ТОГО</b> 👇\n\n"
        "Мы практикуем все части экзамена. Но не по шаблону <i>\"сегодня аудирование, завтра чтение\"</i>. Мы смотрим, где у тебя проблемы, и фокусируемся на них. Если западает грамматика — больше времени на неё. Если writing — разбираем структуру и типичные ошибки 📝\n\n"
        "Раз в месяц проводим <i>memory training</i> - отдельное занятие, где учим запоминать слова и конструкции быстрее. Мнемоника, техники повторения, всё что работает. Потому что мы понимаем, что учить по 50 слов в неделю - это <b>ад</b>, если делать это в лоб 😔"
    )


def course_menu() -> str:
    return "К чему вы бы хотели подготовиться?"


def _tg_emoji(fallback: str, emoji_id: str) -> str:
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'


# Custom emoji on the ЕГЭ tariff screen. The character inside the tag is what
# MAX and Telegram clients without custom emoji show instead.
_EGE_SPARK = _tg_emoji("🌟", "5411580276662897671")
_EGE_ARROW_STANDARD = _tg_emoji("🍂", "5440456810672696033")
_EGE_ARROW_PRO = _tg_emoji("🍂", "5429372058427470897")
_EGE_ARROW_VIP = _tg_emoji("🍂", "5440649508675399942")
_EGE_PIN_STANDARD = _tg_emoji("📌", "5460889799755842730")
_EGE_PIN_PRO = _tg_emoji("📌", "5461027178579774083")
_EGE_PIN_VIP = _tg_emoji("📌", "5429265319900243655")
_EGE_ALERT = _tg_emoji("🌟", "5411336395534930322")


def course_ege_page(*, for_max: bool = False) -> str:
    """Tariff explanation for the ЕГЭ course.

    Bold spans follow the saved-message screenshots. Each tariff
    description about Юскулыч is italic from start to end, with the bold
    words still bold inside it.
    ``for_max`` keeps the same words, but swaps Telegram-only markup for a
    plain fallback: custom emoji become the character inside the tag, and the
    green quotation bar becomes a vertical bar.
    """
    spark = _EGE_SPARK
    arrow_standard = _EGE_ARROW_STANDARD
    arrow_pro = _EGE_ARROW_PRO
    arrow_vip = _EGE_ARROW_VIP
    pin_standard = _EGE_PIN_STANDARD
    pin_pro = _EGE_PIN_PRO
    pin_vip = _EGE_PIN_VIP
    alert = _EGE_ALERT
    quote = (
        "<blockquote>Более того, каждые 2 недели мы проводим абсолютно "
        "бесплатное занятие по номерам 19-36</blockquote>"
    )
    if for_max:
        spark = "🌟"
        arrow_standard = arrow_pro = arrow_vip = "🍂"
        pin_standard = pin_pro = pin_vip = "📌"
        alert = "🌟"
        quote = (
            "▍ Более того, каждые 2 недели мы проводим абсолютно "
            "бесплатное занятие по номерам 19-36"
        )

    return (
        "Для вашего удобства мы создали систему <b>тарифов</b>. "
        f"Для наглядности мы продемонстрируем их на <b>Юскулыче</b> {spark}\n\n"
        f'<b>"Стандарт"</b> {arrow_standard}\n'
        f"{pin_standard} <i>Юскулыч является самостоятельным учеником и взял тариф "
        "с <b>3 занятиями</b> в неделю, которые помогут ему наработать сильную базу "
        "и написать <b>ЕГЭ на высокие баллы</b></i>\n\n"
        f'<b>"Про"</b> {arrow_pro}\n'
        f"{pin_pro} <i>Юскулычу все-таки интересно более глубокое погружение в язык. "
        'Помимо 3 занятий в неделю он сможет посещать Speaking Club и 2 доп. '
        'занятия формата "Разбор" (подробнее о форматах в разделе "расписание")</i>\n\n'
        f'<b>"VIP"</b> {arrow_vip}\n'
        f"{pin_vip} <i>Юскулыч уверен в том, что <b>напишет экзамен на 90+</b>, ведь он "
        "заряжен на все 100%. Каждую неделю он может посещать более 5 занятий: "
        '<b>1 "Лекция", 2 занятия, 1 "Разбор" и наши клубы!</b> Более того, его '
        "полностью сопроводят в поступлении в <b>ВУЗ мечты</b>, поэтому он не "
        "волнуется от слова совсем.</i>\n\n"
        f'{alert} Обязательно посмотрите в раздел <b>"Расписание"</b>, там много '
        f"интересного!\n\n"
        f"{quote}"
    )


def materials_profile_menu() -> str:
    return "К чему вы готовитесь? Мы подготовили материалы специально под ваш профиль"


def coming_soon(section: str) -> str:
    return (
        f"<b>{section}</b>\n\n"
        "Раздел уже в разработке — скоро здесь появится вся информация 🚧\n\n"
        "<i>А пока можно записаться на бесплатную консультацию и спросить всё лично</i> 👇"
    )


def schedule_page(*, for_max: bool = False) -> str:
    consult_note = _quote_block(
        "Чуть больше о нашем расписании и бонусах каждого тарифа мы расскажем "
        "на <b>бесплатной консультации</b> 👇",
        for_max=for_max,
    )
    return (
        "А вот и наше общее расписание ЕГЭ 📅\n\n"
        "Мы постарались составить <b>наиболее продуктивное</b> расписание "
        "для наших учеников 👨‍🎓\n"
        "И даже придумали новый формат 🍀\n"
        "<i><b>Разбор</b></i>, где мы отвечаем ваши вопросы и решаем задания "
        "повышенного уровня сложности, чтобы ничего не могло помешать вам "
        "на экзамене/олимпиаде!\n\n"
        f"{consult_note}"
    )


def materials_menu() -> str:
    return (
        "У нас для тебя есть множество авторских материалов, которые мы создавали с душой ❤️\n\n"
        "Выбери подходящий 👇"
    )


def phrases_material() -> str:
    return (
        "<b>Собрали для вас лучшие разговорные фразы, которые всегда используют носители! 😲</b>\n\n"
        "Он поможет тебе не говорить yes/no на каждый вопрос, а отвечать как коренной иностранец))"
    )


def top25_material() -> str:
    return (
        "<b>Мы знаем, как тяжело определиться с вузом для поступления..</b> "
        "<i>Постоянный стресс и неопределенность</i> не только отвлекают от подготовки к экзамену, "
        "но и пагубно влияют на <b>ВАШЕ</b> состояние 😢\n\n"
        "Именно поэтому мы составили для вас файл с <b>лучшими университетами России</b> "
        "со всеми главными критериями, которые могут вам понадобиться! 😉"
    )


def writing_material() -> str:
    return (
        "Для кого то <b>Writing</b> - сущий пустяк, для кого-то <b>самая сложная часть</b> 😖\n\n"
        "<i>В любом случае, эти книги помогут вам научиться писать различные форматы Writing и проведут вас \"за ручку\" <b>с нуля до С1</b></i> 🚀"
    )


def magazines_material() -> str:
    return (
        "Статьи и журналы <b>всегда</b> были лучшим способом практики и изучения языка 🧑‍🏫\n\n"
        "<i>Именно поэтому собрали для вас более 7 журналов, которые можно читать и совершенствовать свой язык🎙️</i>"
    )


def _closed_profile_note(manager_contact: str) -> str:
    return (
        "<b>Важно:</b> если у вас стоит закрытый профиль, мы не сможем связаться с вами. "
        f"В таком случае напишите нам самостоятельно, пожалуйста: {manager_contact} ✏️"
    )


def booking_thanks(manager_contact: str) -> str:
    return (
        "Благодарим за выбор 🌟\n"
        "В ближайшее время мы с Вами свяжемся для назначения времени! ❤️\n\n"
        f"{_closed_profile_note(manager_contact)}"
    )


def _quote_block(text: str, *, for_max: bool) -> str:
    """Telegram green quote bar vs a MAX-safe vertical-bar prefix on every line."""
    if not for_max:
        return f"<blockquote>{text}</blockquote>"
    return "\n".join(f"▍ {line}" if line else "▍" for line in text.split("\n"))


def _lecture_quote(*, for_max: bool) -> str:
    return _quote_block(
        "запись занятия, после которого ты можешь задать все возникшие вопросы "
        "преподавателю в ЛС ✍️\n"
        "Важно, чтобы вы изучили всю информацию по занятию до начала Regulars",
        for_max=for_max,
    )


def _regulars_quote(*, for_max: bool) -> str:
    return _quote_block(
        "наши уроки, которые проходят <b>напрямую</b> с преподавателем в Zoom 👨‍💻\n"
        "Там мы общаемся и погружаемся в английский язык по комфортным материалам "
        "и с нашими <b>лучшими</b> преподавателями!",
        for_max=for_max,
    )


def _razbor_quote(*, for_max: bool) -> str:
    return _quote_block(
        "сюда приходят за ответами на ваши вопросы или <b>БОЛЕЕ глубоким</b> изучением языка ✍️\n"
        "Каждый урок мы тренируем что-то <b>абсолютно новое</b> и "
        "<b>доводим старое до совершенства</b>",
        for_max=for_max,
    )


def _tariff_price(current: str, old: str) -> str:
    return f"<b>Стоимость:</b> {current} <s>{old}</s>"


def tariff_standard_schedule(*, for_max: bool = False) -> str:
    return (
        "Вот твое расписание, по которому будут планироваться занятия 📅\n"
        'На тарифе <b>"Стандарт"</b> у тебя будет проходить <b>3 занятия</b> каждую неделю:\n\n'
        f"<b>Лекция</b>\n"
        f"{_lecture_quote(for_max=for_max)}\n\n"
        f"<b>Regulars</b>\n"
        f"{_regulars_quote(for_max=for_max)}\n\n"
        "Более того, после записи вы получаете доступ к <b>личному кабинету</b> 👨‍💻\n"
        "Там можно найти тонну интересных материалов 📁, домашнее задание, расписание и так далее!\n\n"
        f"{_tariff_price('7.990р', '8.990р')}"
    )


def tariff_pro_schedule(*, for_max: bool = False) -> str:
    return (
        "Вот твое расписание, по которому будут планироваться занятия 📅\n"
        'На тарифе <b>"ПРО"</b> у тебя будет проходить от 3 до 4 <b>занятий</b> каждую неделю:\n\n'
        f"<b>Лекция</b>\n"
        f"{_lecture_quote(for_max=for_max)}\n\n"
        f"<b>Regulars</b>\n"
        f"{_regulars_quote(for_max=for_max)}\n\n"
        f"<b>Разбор</b>\n"
        f"{_razbor_quote(for_max=for_max)}\n\n"
        "<b>Speaking Club</b>\n\n"
        "Также не забываем про бесплатный клуб 19-36 каждые 2 недели!\n\n"
        f"{_tariff_price('10.990р', '13.990р')}"
    )


def tariff_vip_schedule(*, for_max: bool = False) -> str:
    return (
        'Взяв тариф <b>"VIP"</b> вы получаете самое результативное обучение, которое наша школа '
        "тщательно продумала: тут объединяются высокие баллы, понимание языка, и много работы!\n"
        "Вы получаете возможность посещать более <b>5 занятий</b> в неделю и наши бонусы, "
        "о которых можно узнать на консультации 😉\n\n"
        f"<b>Лекция</b>\n"
        f"{_lecture_quote(for_max=for_max)}\n\n"
        f"<b>Regulars</b>\n"
        f"{_regulars_quote(for_max=for_max)}\n\n"
        f"<b>Разбор</b>\n"
        f"{_razbor_quote(for_max=for_max)}\n\n"
        "<b>Speaking Club + Reading Club + Memory Club</b>\n\n"
        "Также не забываем про бесплатный клуб 19-36 каждые 2 недели!\n\n"
        f"{_tariff_price('12.990р', '15.990р')}"
    )


def tariff_schedule_caption(tariff: str, *, for_max: bool = False) -> str:
    if tariff in (OLYMP_TARIFF_BASIC, OLYMP_TARIFF_PRO):
        return olymp_tariff_caption(tariff)
    if tariff == "Стандарт":
        return tariff_standard_schedule(for_max=for_max)
    if tariff == "Про":
        return tariff_pro_schedule(for_max=for_max)
    if tariff == "VIP":
        return tariff_vip_schedule(for_max=for_max)
    return tariff_standard_schedule(for_max=for_max)


# --- Олимпиады (ВсОШ и перечневые) ---
# Formatting follows the screenshot: bold names, prices and key words,
# italic bullet lines. The same markup works in Telegram and MAX.

def _olymp_english_lessons() -> str:
    return (
        "• <i>отработка лексики и грамматики</i>\n"
        "• <i>олимпиадных заданий</i>\n"
        "• <i>форматов Writing, и тд.</i>"
    )


def _olymp_country_study_topics(history_end: str = ".") -> str:
    return (
        f"• <i>разбор истории США, Великобритании и тд{history_end}</i>\n"
        "• <i>Литературы</i>\n"
        "• <i>И остальной, бережно отобранной информации, которыя необходима "
        "для результативного написания олимпиад</i>"
    )


def _olymp_basic_block() -> str:
    return (
        "<b>Базовый - 9.990 руб/месяц</b>\n"
        "- Еженедельно у вас проходит <b>2 занятия</b> Английского, в которые входит:\n"
        f"{_olymp_english_lessons()}\n\n"
        "- Также 1 занятие <b>CountryStudy</b> раз в 2 недели, куда входит:\n"
        f"{_olymp_country_study_topics()}\n\n"
        "- Помощь с подбором перечневых олимпиад\n\n"
        "- А также создание полезных шпаргалок 🤫"
    )


def _olymp_pro_block() -> str:
    return (
        "<b>Про - 12.990 руб/месяц</b>\n\n"
        "- Еженедельно проходит <b>3 занятия</b>, которые включают <b>2 занятия</b> "
        "Английского, в которые входит:\n"
        f"{_olymp_english_lessons()}\n\n"
        "- Также 1 занятие <b>CountryStudy</b>\n"
        f"{_olymp_country_study_topics(history_end='')}\n\n"
        "- <b>Speaking Club</b> (1 занятие в месяц)\n\n"
        "- <b>Reading Club</b> (1 занятие в месяц)\n\n"
        "- Помощь с подбором Олимпиад + регистрация + создание <b>личного файла</b> "
        "со всеми важными сроками\n\n"
        "- <b>Зачеты</b> по пройденным темам за месяц 📖\n\n"
        "- <b>+2 занятия</b> в месяц, где мы разбираем олимпиадные задания "
        "повышенной сложности ⬆️\n\n"
        "- А также создание полезных шпаргалок 🤫"
    )


def _olymp_schedule_note() -> str:
    return "Расписание согласуется лично при создании группы!)"


def course_olymp_page() -> str:
    """Both olympiad tariffs on one screen, like the ЕГЭ tariff page."""
    return (
        "При подготовке ко ВсОШ и Перечневым Олимпиадам у нас есть 2 тарифа:\n\n"
        f"{_olymp_basic_block()}\n\n"
        f"{_olymp_pro_block()}\n\n\n"
        f"{_olymp_schedule_note()}"
    )


def olymp_tariff_caption(tariff: str) -> str:
    """Caption under the BASIC / PRO schedule picture."""
    block = _olymp_pro_block() if tariff == OLYMP_TARIFF_PRO else _olymp_basic_block()
    return (
        f"{block}\n\n"
        f"{_olymp_schedule_note()}"
    )


# MAX does not give the bot the user's phone number, so we ask them to call.
MAX_BOOKING_PHONE = "89172676373"


def max_booking_thanks() -> str:
    """Shown in MAX after any booking: consultation or course."""
    return (
        "К сожалению, так как в Максе мы не можем получить Ваш номер, очень просим "
        f"позвонить нам <b>{MAX_BOOKING_PHONE}</b>, чтобы мы могли с вами связаться! 🙋🏻‍♂️\n\n"
        "Благодарим вас за заявку и Хорошего дня!\n"
        "С нетерпением ждем вашего звонка/сообщения!"
    )


def course_booking_thanks(manager_contact: str) -> str:
    return (
        "Благодарим за запись на курс 🌟\n"
        "В ближайшее время мы с Вами свяжемся, чтобы обсудить детали! ❤️\n\n"
        f"{_closed_profile_note(manager_contact)}"
    )


def admin_course_booking_message(
    *,
    user_id: int,
    username: str,
    first_name: str,
    last_name: str,
    language: str,
    profile_hint: str,
    tariff: str,
) -> str:
    return (
        "🔔 <b>НОВАЯ ЗАПИСЬ НА КУРС!</b>\n\n"
        "<b>Курс:</b> ЕГЭ\n"
        f"<b>Тариф:</b> {_esc(tariff)}\n\n"
        f"<b>User ID:</b> <code>{user_id}</code>\n"
        f"<b>Username:</b> {_esc(username)}\n"
        f"<b>Имя:</b> {_esc(first_name)}\n"
        f"<b>Фамилия:</b> {_esc(last_name)}\n"
        f"<b>Язык:</b> {_esc(language)}\n\n"
        f"<i>Профиль:</i> {_esc(profile_hint)}"
    )


def admin_booking_message(
    *,
    user_id: int,
    username: str,
    first_name: str,
    last_name: str,
    language: str,
    profile_hint: str,
) -> str:
    return (
        "🔔 <b>НОВАЯ ЗАПИСЬ НА КОНСУЛЬТАЦИЮ!</b>\n\n"
        f"<b>User ID:</b> <code>{user_id}</code>\n"
        f"<b>Username:</b> {_esc(username)}\n"
        f"<b>Имя:</b> {_esc(first_name)}\n"
        f"<b>Фамилия:</b> {_esc(last_name)}\n"
        f"<b>Язык:</b> {_esc(language)}\n\n"
        f"<i>Профиль:</i> {_esc(profile_hint)}"
    )


def help_text() -> str:
    return (
        "<b>Как пользоваться ботом</b>\n\n"
        "/start — открыть главное меню\n"
        "/help — показать эту подсказку\n\n"
        "Все разделы открываются кнопками под сообщениями. "
        "Если остался вопрос, нажмите «Задать вопрос ✏️» в главном меню — "
        "мы ответим в течение получаса."
    )
