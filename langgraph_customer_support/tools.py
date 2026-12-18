import json
import threading
import time

from pathlib import Path
from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState


# Müşteri veri tabanını yükle
DATA_FILE = Path(__file__).with_name("customers.json")

CUSTOMERS = json.loads(
    DATA_FILE.read_text(encoding="utf-8")
)


# API gecikmesini simüle etmek için bekleme süresi
DELAY_SECONDS = 2.0


# Paralel tool çağrılarını gözlemlemek için
T0 = time.perf_counter()
EVENTS = []
LOCK = threading.Lock()


# Müşteri bilgilerini getir
def get_customer(customer_id: str) -> dict:

    if customer_id not in CUSTOMERS:

        raise ValueError("Müşteri bulunamadı.")

    return CUSTOMERS[customer_id]


# Tool çalışma zamanlarını terminalde göster
def log_event(name: str, phase: str):

    with LOCK:

        now = time.perf_counter()

        EVENTS.append(
            (name, phase, now)
        )

        print(
            f"[{now - T0:.3f}s] "
            f"[{threading.current_thread().name}] "
            f"{name}: {phase}",
            flush=True
        )


# --------------------------------------------------
# TOOL 1 - MANUAL TOOL CALLING
# --------------------------------------------------

@tool
def get_customer_name(customer_id: str) -> str:
    """
    Müşteri numarasına karşılık gelen müşteri adını getirir.
    """

    customer = get_customer(customer_id)

    return customer["name"]


# --------------------------------------------------
# TOOL 2 - AGENTIC TOOL CALLING
# --------------------------------------------------

@tool
def get_debt(
    customer_id: Annotated[
        str,
        InjectedState("customer_id")
    ]
) -> str:
    """
    Oturumdaki müşterinin borcu olup olmadığını
    ve TL cinsinden borç tutarını getirir.
    """

    log_event("get_debt", "START")

    try:

        # API gecikmesini simüle et
        time.sleep(DELAY_SECONDS)

        customer = get_customer(customer_id)

        debt = customer["debt"]

        return json.dumps(
            debt,
            ensure_ascii=False
        )

    finally:

        log_event("get_debt", "END")


# --------------------------------------------------
# TOOL 3 - AGENTIC TOOL CALLING
# --------------------------------------------------

@tool
def get_deposit_rates(
    customer_id: Annotated[
        str,
        InjectedState("customer_id")
    ]
) -> str:
    """
    Oturumdaki müşterinin vade gününe göre
    örnek yıllık brüt mevduat oranlarını getirir.
    """

    log_event("get_deposit_rates", "START")

    try:

        # API gecikmesini simüle et
        time.sleep(DELAY_SECONDS)

        customer = get_customer(customer_id)

        rates = customer["deposit_rates"]

        return json.dumps(
            {
                "demo": True,
                "rates": rates
            },
            ensure_ascii=False
        )

    finally:

        log_event("get_deposit_rates", "END")