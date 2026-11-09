"""Отправитель. Пример: python producer.py --variant 4 --queue ikbo-64-23_kozlov --body 2"""
import json
import time
from datetime import datetime, timezone
from uuid import uuid4
import pika
from common import connect, parser, topology, VARIANTS


def main():
    p = parser('Отправка сообщения о завершении аренды через RabbitMQ')
    p.add_argument('--body', required=True, help='Тело UTF-8; в варианте 4 — число секунд')
    p.add_argument('--key', default='rental.completed')
    args = p.parse_args()
    with connect() as conn:
        ch = conn.channel()
        exchange = topology(ch, args.queue, args.variant)
        ch.confirm_delivery()
        event_id = str(uuid4())
        start = time.monotonic()
        ch.basic_publish(exchange=exchange, routing_key=args.key,
            body=args.body.encode('utf-8'), mandatory=True,
            properties=pika.BasicProperties(
                content_type='text/plain', content_encoding='utf-8',
                delivery_mode=2 if VARIANTS[args.variant][1] else 1,
                message_id=event_id, type='rental.completed',
                timestamp=int(time.time()),
                headers={'rental_id': 'rental-001', 'car_id': 'car-101',
                         'user_id': 'user-007', 'schema_version': 1}))
        print(json.dumps({'at': datetime.now(timezone.utc).isoformat(), 'status': 'SENT',
            'message_id': event_id, 'exchange': exchange, 'key': args.key,
            'body': args.body, 'publish_ms': round((time.monotonic()-start)*1000, 2)},
            ensure_ascii=False), flush=True)

if __name__ == '__main__':
    main()
