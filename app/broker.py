import os
import json
import pika

QUEUE_NAME = "booking_events"


def publish_booking(booking):
    url = os.getenv("RABBITMQ_URL")

    if not url:
        return

    connection = None

    try:
        params = pika.URLParameters(url)
        params.socket_timeout = 3
        params.blocked_connection_timeout = 3

        connection = pika.BlockingConnection(params)
        channel = connection.channel()

        channel.queue_declare(
            queue=QUEUE_NAME,
            durable=True
        )

        message = {
            "event": "booking_created",
            "booking": booking
        }

        channel.basic_publish(
            exchange="",
            routing_key=QUEUE_NAME,
            body=json.dumps(message, ensure_ascii=False),
            properties=pika.BasicProperties(
                delivery_mode=2,
                content_type="application/json"
            )
        )

        print(f"Published event: {message}", flush=True)

    except (pika.exceptions.AMQPError, OSError) as exc:
        print(f"RabbitMQ error: {exc}", flush=True)

    finally:
        if connection is not None and connection.is_open:
            connection.close()
