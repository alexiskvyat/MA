# Задание 2. Контракты сообщений каршеринга

Это проект обмена сообщениями для контекстов из практических № 1–4. В задании 2 требуется перечисление и описание сообщений; запуск всех бизнес-сервисов в практическую № 5 не входит. Названия ключей нормализованы на английском. Реализованный учебный стенд задания 1 использует отдельную очередь и числовое тело варианта 4.

## Сервисы и очереди

users — управление пользователями; data — управление данными; booking — управление бронированием; rental — управление арендой; tariffs — управление тарифами; finance — управление финансами (оплата и штрафы); fleet — управление автопарком (автомобиль и обслуживание).

Общий обменник `carsharing.events`: direct, durable=true, auto_delete=false. Каждый сервис имеет свою очередь `carsharing.<service>`: classic, durable=true, exclusive=false, auto_delete=false. Для каждой подписки создаётся отдельный binding с полным точным ключом. Если событие нужно двум сервисам, оно копируется в две очереди; два экземпляра одного сервиса читают общую очередь и делят нагрузку. Для всех очередей manual ACK после успешного изменения данных и prefetch=1; публикация persistent, publisher confirms, mandatory=true. Это проектные настройки, не утверждение об их развёртывании в стенде.

## Общая структура JSON

```json
{
  "event_id": "28f0833a-3c14-4d96-a528-784d1ca1e415",
  "event_type": "rental.completed",
  "schema_version": 1,
  "occurred_at": "2026-11-10T00:00:00Z",
  "producer": "rental",
  "correlation_id": "b1e47a01-47ce-460a-a4a3-173c5ba84312",
  "aggregate_version": 3,
  "data": {
    "rental_id": "73b2a551-a925-42d7-96fd-e32900a4c342",
    "user_id": "bfe93c04-9361-454a-a0ae-60935c732d74",
    "car_id": "7a25992c-b2be-4944-a641-b7acc2b5dc37",
    "tariff_id": "eaf4d4d4-0067-4f61-89da-b20026606c36",
    "duration_seconds": 1200,
    "distance_km": "8.5",
    "ended_at": "2026-11-10T00:00:00Z"
  }
}
```

Все поля оболочки обязательны; content_type=application/json, content_encoding=utf-8, message_id=event_id, routing_key=event_type. UUID — строка идентификатора; datetime — ISO 8601 UTC; decimal — десятичная строка; int — целое. Денежные суммы в минимальных единицах валюты (копейках), duration_seconds ≥ 0, distance_km ≥ 0, fuel_percent ∈ [0,100], currency — ISO 4217. Статусы автомобиля: available, reserved, rented, maintenance. Ссылки на документы и фотографии — идентификаторы хранилища; данные карты и сами документы через брокер не передаются.

## Каталог

| Событие / издатель | Поля data | Подписчики и обработка |
|---|---|---|
| `user.registered` / users | user_id:uuid<br>registered_at:datetime | data: создать карточку документов |
| `user.authorized` / users | user_id:uuid<br>session_id:uuid<br>authorized_at:datetime | data: зафиксировать вход и обновить сведения об активности |
| `documents.uploaded` / data | user_id:uuid<br>document_set_id:uuid<br>document_refs:array[string] | data: запустить верификацию документов |
| `documents.verified` / data | user_id:uuid<br>verification_id:uuid<br>verified_at:datetime | users: отметить допуск; booking: обновить проекцию допуска |
| `documents.rejected` / data | user_id:uuid<br>verification_id:uuid<br>reason:string | users: снять допуск; booking: запретить новые бронирования |
| `user.blocked` / data | user_id:uuid<br>reason:string<br>blocked_at:datetime | users: заблокировать профиль; booking: отменить бронь; rental: зарегистрировать запрет новых аренд |
| `car.selected` / booking | user_id:uuid<br>car_id:uuid<br>tariff_id:uuid | tariffs: подготовить предварительный расчёт |
| `booking.created` / booking | booking_id:uuid<br>user_id:uuid<br>car_id:uuid<br>expires_at:datetime | fleet: установить резерв; rental: подготовить данные будущей аренды |
| `booking.cancelled` / booking | booking_id:uuid<br>car_id:uuid<br>reason:string | fleet: снять резерв; rental: удалить подготовленный черновик |
| `booking.expired` / booking | booking_id:uuid<br>car_id:uuid<br>expired_at:datetime | fleet: снять резерв; rental: закрыть черновик |
| `rental.inspection_submitted` / rental | rental_id:uuid<br>car_id:uuid<br>photo_refs:array[string]<br>damages:array[string] | fleet: сохранить результат осмотра и выявленные повреждения |
| `rental.started` / rental | rental_id:uuid<br>booking_id:uuid<br>user_id:uuid<br>car_id:uuid<br>tariff_id:uuid<br>started_at:datetime | booking: закрыть бронь; fleet: установить статус rented |
| `rental.paused` / rental | rental_id:uuid<br>car_id:uuid<br>paused_at:datetime | tariffs: учесть интервал тарифа ожидания; fleet: обновить состояние |
| `rental.resumed` / rental | rental_id:uuid<br>car_id:uuid<br>resumed_at:datetime | tariffs: завершить интервал ожидания; fleet: обновить состояние |
| `rental.completed` / rental | rental_id:uuid<br>user_id:uuid<br>car_id:uuid<br>tariff_id:uuid<br>duration_seconds:int<br>distance_km:decimal<br>ended_at:datetime | tariffs: рассчитать итог; fleet: проверить состояние и обновить доступность |
| `tariff.estimate_calculated` / tariffs | user_id:uuid<br>car_id:uuid<br>tariff_id:uuid<br>amount_minor:int<br>currency:string | booking: показать оценку; rental: сохранить предварительную стоимость |
| `tariff.total_calculated` / tariffs | rental_id:uuid<br>user_id:uuid<br>amount_minor:int<br>currency:string | finance: сформировать начисление и инициировать оплату |
| `payment.card_bound` / finance | user_id:uuid<br>payment_method_id:uuid<br>card_last4:string | users: сохранить маскированное представление способа оплаты |
| `payment.succeeded` / finance | payment_id:uuid<br>rental_id:uuid<br>user_id:uuid<br>amount_minor:int<br>currency:string | rental: отметить оплату; data: обновить сведения о задолженности |
| `payment.failed` / finance | payment_id:uuid<br>rental_id:uuid<br>user_id:uuid<br>reason:string<br>amount_minor:int | data: зафиксировать задолженность; users: обновить финансовый статус |
| `payment.refunded` / finance | payment_id:uuid<br>refund_id:uuid<br>rental_id:uuid<br>user_id:uuid<br>amount_minor:int | rental: отразить возврат; data: скорректировать задолженность |
| `fine.assessed` / finance | fine_id:uuid<br>rental_id:uuid<br>user_id:uuid<br>amount_minor:int<br>reason:string | data: пересчитать задолженность; users: отобразить штраф |
| `car.location_updated` / fleet | car_id:uuid<br>latitude:decimal<br>longitude:decimal<br>observed_at:datetime | booking: обновить проекцию расположения доступных автомобилей |
| `car.fuel_updated` / fleet | car_id:uuid<br>fuel_percent:decimal<br>observed_at:datetime | fleet: проверить порог топлива и сформировать заявку на заправку |
| `car.availability_changed` / fleet | car_id:uuid<br>status:string<br>changed_at:datetime | booking: обновить список доступных автомобилей |
| `refuel.requested` / fleet | request_id:uuid<br>car_id:uuid<br>fuel_percent:decimal | fleet: создать задание в модуле обслуживания и назначить исполнителя |
| `car.refueled` / fleet | request_id:uuid<br>car_id:uuid<br>fuel_percent:decimal<br>completed_at:datetime | fleet: закрыть заявку и пересчитать доступность; booking: обновить состояние |

## Обработка ошибок и повторов

Рекомендуемая реализация бизнес-потребителей: фиксировать event_id вместе с результатом транзакции, повтор уже обработанного события подтверждать без повторного списания; устаревшее aggregate_version не применять к проекции. Временные ошибки направлять в очередь отложенных повторов с ограничением попыток, после исчерпания — в DLQ. Некорректный контракт отправлять в DLQ без бесконечного requeue. Для атомарности публикации после изменения БД применять outbox. Эти механизмы описаны как решения для будущих сервисов и не реализованы в лабораторных producer/consumer.

Выбор автомобиля и изменение доступности должны подтверждаться владельцем агрегата: асинхронная проекция списка не гарантирует отсутствие гонок. Проверки допуска и расчёт стоимости по запросу могут оставаться синхронными, как в № 4; REST API и полноценная бизнес-логика относятся к последующим работам. Внешние эквайринг, ГАИ и телематика — интеграции, а не дополнительные внутренние контексты.

Источник: «МА_ПР_1-4_КВЛ_v3.pdf», рисунки 12 и 14; «МА_Методичка_Семинарские_занятия.pdf», практическая № 5, страницы 23–33. Дополнены отрицательный результат верификации и уточняющие поля контрактов; это проектные решения, а не дословные названия всех стикеров.
