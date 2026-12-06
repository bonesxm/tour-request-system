# Лабораторная работа № 4. Требования к TourFlow

TourFlow помогает менеджеру турагентства зарегистрировать обращение, передать заявку в работу, изменить её статус и найти запись при следующем обращении. Клиент связывается с агентством через привычные каналы. Заявки в системе ведут сотрудники.

## 1. Стейкхолдеры и коммуникации

![Матрица влияния и интереса TourFlow](Матрица_влияния_и_интереса_ЛЗ4.svg)

Бизнес-заказчик определяет приоритеты, менеджеры проверяют рабочие сценарии, администратор и специалист по ИБ участвуют в подготовке запуска. Преподаватель принимает учебную работу. План коммуникаций и сводка изменений после интервью включены в [рабочую книгу](ЛЗ_4_Турагентство_доработано.xlsx).

## 2. Story Map

![Карта пользовательских историй с границей MVP](Story_Map_TourFlow_LZ4.svg)

В первом релизе менеджер входит в систему, открывает форму, вносит данные, сохраняет заявку, назначает ответственного, меняет статус и ищет заявку. Редактирование, история изменений и два отчёта выделены в следующий релиз.

## 3. Бэклог

| ID | История | Этап | GitHub Issue |
| --- | --- | --- | --- |
| US-01 | Вход в систему | MVP | [#12](https://github.com/bonesxm/tour-request-system/issues/12) |
| US-02a | Открытие формы создания заявки | MVP | [#13](https://github.com/bonesxm/tour-request-system/issues/13) |
| US-02b | Ввод основных данных заявки | MVP | [#30](https://github.com/bonesxm/tour-request-system/issues/30) |
| US-03 | Данные клиента | MVP | [#14](https://github.com/bonesxm/tour-request-system/issues/14) |
| US-04 | Направление | MVP | [#15](https://github.com/bonesxm/tour-request-system/issues/15) |
| US-05 | Даты поездки | MVP | [#16](https://github.com/bonesxm/tour-request-system/issues/16) |
| US-06 | Количество туристов | MVP | [#17](https://github.com/bonesxm/tour-request-system/issues/17) |
| US-07 | Бюджет | MVP | [#18](https://github.com/bonesxm/tour-request-system/issues/18) |
| US-08 | Пожелания клиента | MVP | [#19](https://github.com/bonesxm/tour-request-system/issues/19) |
| US-09 | Сохранение заявки | MVP | [#20](https://github.com/bonesxm/tour-request-system/issues/20) |
| US-10 | Редактирование заявки | После MVP | [#21](https://github.com/bonesxm/tour-request-system/issues/21) |
| US-11 | Назначение менеджера | MVP | [#22](https://github.com/bonesxm/tour-request-system/issues/22) |
| US-12 | Изменение статуса | MVP | [#29](https://github.com/bonesxm/tour-request-system/issues/29) |
| US-13 | Список заявок | MVP | [#23](https://github.com/bonesxm/tour-request-system/issues/23) |
| US-14 | Поиск заявки | MVP | [#24](https://github.com/bonesxm/tour-request-system/issues/24) |
| US-15 | Фильтрация по статусу | MVP | [#25](https://github.com/bonesxm/tour-request-system/issues/25) |
| US-16 | История изменений | После MVP | [#26](https://github.com/bonesxm/tour-request-system/issues/26) |
| US-17 | Количество заявок по статусам | После MVP | [#27](https://github.com/bonesxm/tour-request-system/issues/27) |
| US-18 | Статистика заявок | После MVP | [#28](https://github.com/bonesxm/tour-request-system/issues/28) |

## 4. Приёмка и требования к качеству

Для всех 19 историй подготовлены обычные и отрицательные сценарии Given–When–Then. Они собраны в [CSV с критериями приёмки](Acceptance_Criteria_All_Stories.csv).

В [рабочей книге](ЛЗ_4_Турагентство_доработано.xlsx) есть 20 нефункциональных требований с целями, методами проверки и открытыми уточнениями. В таблице отражены проектные цели для будущих проверок.
