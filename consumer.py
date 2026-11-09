"""Получатель: симуляция нагрузки, ручное подтверждение, prefetch=1."""
import json
import time
from datetime import datetime, timezone
from common import connect, parser, topology, delay


def log(**values):
    print(json.dumps({'at': datetime.now(timezone.utc).isoformat(), **values},
                     ensure_ascii=False), flush=True)


def main():
    p = parser('Получение сообщения и симуляция обработки аренды')
    p.add_argument('--name', default='worker-1')
    p.add_argument('--limit', type=int, default=0, help='0: ожидать без ограничения')
    args = p.parse_args()
    with connect() as conn:
        ch = conn.channel()
        topology(ch, args.queue, args.variant)
        ch.basic_qos(prefetch_count=1)
        count = 0
        def callback(channel, method, properties, body):
            nonlocal count
            try:
                seconds = delay(body, args.variant)
            except (ValueError, UnicodeDecodeError) as error:
                log(worker=args.name, status='REJECTED', error=str(error))
                channel.basic_nack(method.delivery_tag, requeue=False)
                return
            log(worker=args.name, status='RECEIVED', message_id=properties.message_id,
                body=body.decode('utf-8'), delay_seconds=seconds, redelivered=method.redelivered)
            start = time.monotonic()
            time.sleep(seconds)
            channel.basic_ack(method.delivery_tag)
            log(worker=args.name, status='ACK', message_id=properties.message_id,
                elapsed_seconds=round(time.monotonic()-start, 3))
            count += 1
            if args.limit and count >= args.limit:
                channel.stop_consuming()
        ch.basic_consume(queue=args.queue, on_message_callback=callback, auto_ack=False)
        log(worker=args.name, status='WAITING', queue=args.queue, variant=args.variant,
            prefetch=1, auto_ack=False)
        try:
            ch.start_consuming()
        except KeyboardInterrupt:
            ch.stop_consuming()

if __name__ == '__main__':
    main()
