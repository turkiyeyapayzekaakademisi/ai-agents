from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text


# Rich terminal nesnesi
console = Console()


# Uzun listelerde son 5 kaydın gösterilmesi
def _show_items(items: list[str], limit: int = 5) -> str:

    if not items:
        return "-"

    prefix = (
        f"({len(items)} toplam; son {limit})\n"
        if len(items) > limit
        else ""
    )

    return prefix + "\n".join(items[-limit:])


# State panelinin oluşturulması
def build_state_panel(state: dict) -> Panel:

    # Tablo oluştur
    table = Table.grid(padding=(0, 2))

    table.add_column(
        style="bold cyan",
        width=23
    )

    table.add_column(ratio=1)

    # İşlem durumuna göre renk belirle
    status = state.get("status", "Bekliyor")

    colors = {
        "Çalışıyor": "yellow",
        "Tamamlandı": "green",
        "Hata": "red",
        "İptal": "yellow"
    }

    # Mevcut adım
    table.add_row(
        "Mevcut Adım",
        Text(state.get("current_step", "-"))
    )

    # Mevcut görev
    task = state.get("current_task", "-")

    table.add_row(
        "Mevcut Görev",
        Text(
            task[:160]
            + ("..." if len(task) > 160 else "")
        )
    )

    # Tamamlanan adımlar
    table.add_row(
        "Tamamlanan Adımlar",
        Text(
            _show_items(
                state.get("completed_steps", [])
            )
        )
    )

    # Ara sonuçlar
    table.add_row(
        "Ara Sonuçlar",
        Text(
            _show_items(
                state.get("intermediate_results", [])
            )
        )
    )

    # Kullanılan tool'lar
    table.add_row(
        "Kullanılan Araçlar",
        Text(
            ", ".join(
                state.get("used_tools", [])
            ) or "-"
        )
    )

    # İşlem durumu
    table.add_row(
        "İşlem Durumu",
        Text(
            status,
            style=colors.get(status, "white")
        )
    )

    # State içerisindeki mesaj sayısı
    table.add_row(
        "Mesaj Sayısı",
        Text(
            str(len(state.get("messages", [])))
        )
    )

    # State panelini döndür
    return Panel(
        table,
        title="State (Mevcut Durum)",
        border_style=colors.get(status, "blue")
    )