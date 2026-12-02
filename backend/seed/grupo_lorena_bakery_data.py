"""Productos de mostrador de Grupo Lorena: lo que hornea la panadería y las bebidas (V6f, UX bloque 3).

Grupo Lorena hornea pan y pasteles con sus insumos y los vende en mostrador, en caja y por mayoreo. Los
elaborados no se compran: entran al inventario por un ajuste de entrada con su costo de producción. Las
bebidas embotelladas se compran hechas y se revenden; en la demostración su existencia inicial entra
igual, por ajuste de entrada. Los insumos (harinas, azúcar, lácteos, empaques…) quedan como no
vendibles: se compran y se consumen.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

D = Decimal


@dataclass(frozen=True, slots=True)
class BakeryProduct:
    sku: str
    name: str
    presentation: str
    description: str
    #: Precio de mostrador con IVA, por unidad.
    counter_price: Decimal
    #: Costo de producción por unidad (sin IVA).
    unit_cost: Decimal
    #: Unidades por bandeja o caja de producción (una unidad logística).
    pack: int
    unit_weight_kg: Decimal
    unit_volume_m3: Decimal
    keywords: tuple[str, ...] = ()
    #: Foto de Unsplash (licencia libre de Unsplash), referenciada por URL: ``(id, autor)``.
    photo: tuple[str, str] | None = None
    #: Subcategoría: es el filtro de la caja.
    subcategory: str = "Pan dulce"
    category: str = "Panadería y Repostería"
    #: Las bebidas se compran hechas; lo horneado no.
    purchasable: bool = False

    @property
    def image_url(self) -> str | None:
        if self.photo is None:
            return None
        return f"https://images.unsplash.com/{self.photo[0]}?auto=format&fit=crop&w=600&q=70"


BAKERY_CATEGORY = "Panadería y Repostería"
DRINKS_CATEGORY = "Bebidas y Cafetería"
#: Subcategoría donde estaba todo antes de separar pan salado, pan dulce y pasteles.
LEGACY_SUBCATEGORY = "Pan y Pasteles"
SUBCATEGORY_DESCRIPTIONS: dict[str, str] = {
    "Pan salado": "Pan del día para acompañar las comidas.",
    "Pan dulce": "Pan dulce tradicional y hojaldres.",
    "Pasteles": "Pasteles enteros para celebraciones.",
    "Bebidas": "Bebidas embotelladas y enlatadas para llevar.",
}

BAKERY: tuple[BakeryProduct, ...] = (
    BakeryProduct(
        "PRD-PAN-101",
        "Pan francés",
        "Unidad",
        "Pan francés horneado del día, corteza dorada y miga suave.",
        D("0.15"),
        D("0.05"),
        50,
        D("0.060"),
        D("0.0004"),
        ("pan", "francés", "baguette"),
        ("photo-1757332914512-ffaf5b521ba8", "Daniel Dan"),
        subcategory="Pan salado",
    ),
    BakeryProduct(
        "PRD-PAN-102",
        "Semita de piña",
        "Unidad",
        "Semita tradicional rellena de jalea de piña.",
        D("0.85"),
        D("0.30"),
        12,
        D("0.120"),
        D("0.0008"),
        ("semita", "piña", "pan dulce"),
        ("photo-1649568930341-75633a608a89", "Prithvish Chakravarti"),
    ),
    BakeryProduct(
        "PRD-PAN-103",
        "Quesadilla salvadoreña",
        "Porción",
        "Quesadilla de queso y crema horneada en molde, por porción.",
        D("1.25"),
        D("0.45"),
        12,
        D("0.150"),
        D("0.0006"),
        ("quesadilla", "pan dulce"),
        ("photo-1574684117906-450bb1498b8a", "Obi"),
    ),
    BakeryProduct(
        "PRD-PAN-104",
        "Cuernito de mantequilla",
        "Unidad",
        "Cuernito hojaldrado con mantequilla.",
        D("0.75"),
        D("0.25"),
        24,
        D("0.070"),
        D("0.0005"),
        ("cuernito", "croissant", "hojaldre"),
        ("photo-1565182363525-f95648bbeee0", "Sergio Arze"),
    ),
    BakeryProduct(
        "PRD-PAS-105",
        "Pastel de chocolate 8 pulgadas",
        "Pastel entero",
        "Pastel de chocolate con cobertura semiamarga, 8 pulgadas (10 porciones).",
        D("18.00"),
        D("6.50"),
        1,
        D("1.400"),
        D("0.0090"),
        ("pastel", "chocolate"),
        ("photo-1578985545062-69928b1d9587", "David Holifield"),
        subcategory="Pasteles",
    ),
    BakeryProduct(
        "PRD-PAS-106",
        "Pastel tres leches 8 pulgadas",
        "Pastel entero",
        "Pastel tres leches con merengue, 8 pulgadas (10 porciones).",
        D("16.50"),
        D("6.00"),
        1,
        D("1.600"),
        D("0.0090"),
        ("pastel", "tres leches"),
        ("photo-1641848421644-a1603f016f51", "Léo Roza"),
        subcategory="Pasteles",
    ),
)
BAKERY_BY_SKU = {product.sku: product for product in BAKERY}

DRINKS: tuple[BakeryProduct, ...] = (
    BakeryProduct(
        "PRD-BEB-201",
        "Agua embotellada 600 ml",
        "Botella 600 ml",
        "Agua purificada en botella de 600 ml.",
        D("0.60"),
        D("0.25"),
        24,
        D("0.620"),
        D("0.0007"),
        ("agua", "botella", "bebida"),
        ("photo-1782835277155-5f1304de2b92", "Vidak"),
        subcategory="Bebidas",
        category=DRINKS_CATEGORY,
        purchasable=True,
    ),
    BakeryProduct(
        "PRD-BEB-202",
        "Gaseosa en lata 355 ml",
        "Lata 355 ml",
        "Bebida carbonatada en lata de 355 ml.",
        D("0.85"),
        D("0.40"),
        24,
        D("0.370"),
        D("0.0004"),
        ("gaseosa", "soda", "lata", "bebida"),
        ("photo-1697638322890-298681e62486", "Lal Mahammad"),
        subcategory="Bebidas",
        category=DRINKS_CATEGORY,
        purchasable=True,
    ),
    BakeryProduct(
        "PRD-BEB-203",
        "Jugo de naranja 500 ml",
        "Botella 500 ml",
        "Jugo de naranja pasteurizado en botella de 500 ml.",
        D("1.10"),
        D("0.50"),
        12,
        D("0.530"),
        D("0.0006"),
        ("jugo", "naranja", "bebida"),
        ("photo-1650547002676-7cd5dea3175e", "Andrew Kayani"),
        subcategory="Bebidas",
        category=DRINKS_CATEGORY,
        purchasable=True,
    ),
)
#: Todo lo que se vende en mostrador y en caja.
COUNTER_PRODUCTS: tuple[BakeryProduct, ...] = BAKERY + DRINKS
COUNTER_BY_SKU = {product.sku: product for product in COUNTER_PRODUCTS}

#: Insumos de la semilla del catálogo: se compran y se consumen en la panadería, no se venden.
SUPPLY_SKUS: tuple[str, ...] = (
    "PRD-HAR-001",
    "PRD-LAC-002",
    "PRD-HAR-003",
    "PRD-AZU-004",
    "PRD-LEV-005",
    "PRD-CHO-006",
    "PRD-REL-007",
    "PRD-MAR-008",
    "PRD-EMP-009",
    "PRD-EMP-010",
    "PRD-CAF-011",
    "PRD-JAR-012",
)

#: Topes de descuento de los roles de caja (V6c): sin topes, un rol no puede dar descuento.
POS_ROLE_POLICIES: dict[str, tuple[Decimal, Decimal]] = {
    "CAJERO": (D("3"), D("0")),
    "SUPERVISOR_TIENDA": (D("10"), D("5")),
}


def box_measures(sku: str, units: Decimal) -> tuple[Decimal, Decimal]:
    """Peso (kg) y volumen (m³) de una bandeja o caja con ``units`` piezas."""

    product = COUNTER_BY_SKU[sku]
    weight = (product.unit_weight_kg * units).quantize(D("0.001"))
    volume = max((product.unit_volume_m3 * units).quantize(D("0.0001")), D("0.0001"))
    return weight, volume


def wholesale_check() -> None:
    """Los precios dejan al menos 35 % de margen en mostrador y 20 % en mayoreo (sin IVA)."""

    for product in COUNTER_PRODUCTS:
        net = product.counter_price / D("1.13")
        assert (net - product.unit_cost) / net >= D("0.35"), product.sku
        wholesale = net * D("0.90")
        assert (wholesale - product.unit_cost) / wholesale >= D("0.20"), product.sku
