"""Fotos de los repuestos de Impor Repuestos (paso ``photos``).

Cada producto lleva de portada su foto de Wikimedia Commons (``PRODUCT_PHOTOS``). En una base ya
sembrada con las fotos genéricas, la portada se cambia por la API como lo haría un usuario.
"""

from __future__ import annotations

from seed.impor_repuestos_data import COMPANY_ID, PARTS


def cover(name: str, url: str) -> dict[str, object]:
    return {
        "source_type": "external",
        "url": url,
        "alt_text": f"{name} (foto de referencia, Wikimedia Commons)"[:160],
        "position": 0,
        "is_cover": True,
    }


async def seed() -> bool:
    from seed.seed_impor_repuestos import impor_runtime

    async with impor_runtime() as runtime:
        current = {
            row.sku: row
            for row in await runtime.rows(
                "SELECT p.sku, p.id_product, i.url FROM products p LEFT JOIN product_images i "
                "ON i.product_id = p.id_product AND i.is_cover WHERE p.company_id = :c",
                c=COMPANY_ID,
            )
        }
        changed = 0
        for part in PARTS:
            row = current.get(part.sku)
            if row is None or part.image_url is None or row.url == part.image_url:
                continue
            await runtime.call(
                "PUT",
                f"/catalog/products/{row.id_product}",
                json={"images": [cover(part.name, part.image_url)]},
            )
            changed += 1
        print(f"[seed] Fotos de productos de Impor Repuestos: {changed} cambiadas.")
    return True
