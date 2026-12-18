import os
import time
import pika

QUEUE_NAME = "booking_events"


def callback(channel, method, properties, body):
    message = body.decode("utf-8")

    print(f"Received event: {message}", flush=True)

    channel.basic_ack(
        delivery_tag=method.delivery_tag
    )


def main():
    url = os.environ["RABBITMQ_URL"]

    while True:
        try:
            connection = pika.BlockingConnection(
                pika.URLParameters(url)
            )

            channel = connection.channel()

            channel.queue_declare(
                queue=QUEUE_NAME,
                durable=True
            )

            channel.basic_qos(prefetch_count=1)

            channel.basic_consume(
                queue=QUEUE_NAME,
                on_message_callback=callback
            )

            print("Consumer started", flush=True)

            channel.start_consuming()

        except (pika.exceptions.AMQPError, OSError) as exc:
            print(f"Connection error: {exc}", flush=True)
            time.sleep(3)


if __name__ == "__main__":
    main()
