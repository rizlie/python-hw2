"""Алгоритмы решения вычислительных задач."""

import time
from math import isqrt


def solve_test(seconds: int) -> dict:
    """Выполняет тестовые вычисления заданное время."""
    start = time.monotonic()
    iterations = 0
    checksum = 0

    while time.monotonic() - start < seconds:
        checksum = (checksum + iterations ** 2) % 1000003
        iterations += 1

    return {
        "iterations": iterations,
        "checksum": checksum,
        "elapsed_seconds": round(time.monotonic() - start, 3)
    }


def is_prime(number: int) -> bool:
    """Проверяет, является ли число простым."""
    if number < 2:
        return False

    for divisor in range(2, isqrt(number) + 1):
        if number % divisor == 0:
            return False

    return True


def solve_primes(seconds: int) -> dict:
    """Ищет простые числа в течение заданного времени."""
    start = time.monotonic()
    number = 2
    count = 0
    largest = 0

    while time.monotonic() - start < seconds:
        if is_prime(number):
            count += 1
            largest = number

        number += 1

    return {
        "prime_count": count,
        "largest_prime": largest,
        "elapsed_seconds": round(time.monotonic() - start, 3)
    }
