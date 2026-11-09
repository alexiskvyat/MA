"""Общая конфигурация лабораторного стенда RabbitMQ, практика 5."""
import argparse
import os
import random
import re
import pika

VARIANTS = {1: ('topic', False, True), 2: ('direct', True, False),
            3: ('fanout', False, True), 4: ('direct', True, False)}

def parser(description):
    p = argparse.ArgumentParser(description=description)
    p.add_argument('--variant', type=int, choices=VARIANTS, required=True)
    p.add_argument('--queue', required=True, help='<группа>_<фамилия>, латиницей')
    return p

def connect():
    return pika.BlockingConnection(pika.ConnectionParameters(
        host=os.getenv('RABBITMQ_HOST', 'localhost'),
        port=int(os.getenv('RABBITMQ_PORT', '5672')),
        credentials=pika.PlainCredentials(os.getenv('RABBITMQ_USER', 'student'),
                                         os.getenv('RABBITMQ_PASSWORD', 'carsharing-local')),
        heartbeat=0, blocked_connection_timeout=30))

def topology(ch, queue, variant):
    if not re.fullmatch(r'[a-zA-Z0-9_-]+', queue):
        raise ValueError('Имя очереди: латиница, цифры, дефисы и подчёркивания')
    kind, durable, auto_delete = VARIANTS[variant]
    exchange = queue + '.events'
    ch.exchange_declare(exchange=exchange, exchange_type=kind, durable=durable)
    ch.queue_declare(queue=queue, durable=durable, auto_delete=auto_delete)
    ch.queue_bind(queue=queue, exchange=exchange,
                  routing_key='rental.*' if kind == 'topic' else 'rental.completed')
    return exchange

def delay(body, variant):
    text = body.decode('utf-8')
    if variant == 1:
        return text.count('.')
    if variant == 2:
        return len(text)
    if variant == 3:
        return random.randint(1, 5)
    value = float(text)
    if not 0 <= value < float('inf'):
        raise ValueError('Тело сообщения: конечное неотрицательное число секунд')
    return value
