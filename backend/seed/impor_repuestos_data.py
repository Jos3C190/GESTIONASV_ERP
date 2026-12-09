"""Datos de la demostración de Impor Repuestos (repuestos automotrices, Oriente de El Salvador).

Empresa de demostración para la reunión del 09/12/2026. La dirección y el teléfono de la casa matriz
de Santa Rosa de Lima salen del listado público del negocio (barrio Las Delicias, final de la Ruta
Militar, cerca del Puente Cadenas). Las otras tres sucursales no tienen listado público: se ubican en
el centro comercial de cada ciudad. NIT, NRC, personas, clientes y proveedores son ficticios (los
documentos de identidad empiezan con 0000). Las marcas de los repuestos son marcas reales del rubro
y los precios en USD son de referencia para la demostración.

Las fotos de producto son de Wikimedia Commons (licencias libres), referenciadas por URL.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from urllib.parse import quote
from uuid import UUID

D = Decimal

COMPANY_ID = UUID("619f3be7-c279-4154-b76d-83115b1fa34f")
COMPANY_NAME = "Impor Repuestos, S.A. de C.V."
COMMERCIAL_NAME = "Impor Repuestos"
COMPANY_NIT = "0000-140715-101-7"
COMPANY_NRC = "000123-4"
COMPANY_EMAIL = "facturacion@imporrepuestos.example"
COMPANY_PHONE = "+503 2641-4262"
SLOGAN = "Calidad y garantía en un solo lugar"
DESCRIPTION = (
    "Tu mejor aliado en repuestos automotrices en el Oriente de El Salvador. En Impor Repuestos nos "
    "especializamos en ofrecerte repuestos de calidad, variedad de marcas y precios competitivos, "
    "para que tu vehículo siempre esté en las mejores condiciones."
)
#: Logo servido por el frontend (``frontend/static``).
LOGO_URL = "/images/companies/impor-repuestos-logo.png"
#: Prefijo de las referencias de la demostración en notas y documentos.
REF = "IRDEMO"
#: Correo de los usuarios de demostración.
EMAIL_DOMAIN = "imporrepuestos.example"


@dataclass(frozen=True, slots=True)
class BranchSeed:
    code: str
    name: str
    district: str
    address: str
    latitude: float
    longitude: float
    phone: str
    opening: str
    closing: str
    saturday_closing: str
    is_headquarters: bool = False


HQ = "IR-SRL-01"
BRANCHES: tuple[BranchSeed, ...] = (
    BranchSeed(
        HQ,
        "Impor Repuestos Santa Rosa de Lima (Casa matriz)",
        "Santa Rosa de Lima",
        "Final Ruta Militar, frente a Puente Cadenas, barrio Las Delicias, Santa Rosa de Lima, La Unión",
        13.6262800,
        -87.8868300,
        "+503 2641-4262",
        "07:30",
        "17:30",
        "16:00",
        is_headquarters=True,
    ),
    BranchSeed(
        "IR-USU-01",
        "Impor Repuestos Usulután",
        "Usulután",
        "4.ª Calle Oriente y Avenida Dr. Guandique, barrio La Merced, Usulután",
        13.3446500,
        -88.4365800,
        "+503 2624-3180",
        "07:30",
        "17:00",
        "15:00",
    ),
    BranchSeed(
        "IR-SM-01",
        "Impor Repuestos San Miguel",
        "San Miguel",
        "Avenida Roosevelt Sur y 11.ª Calle Poniente, barrio San Nicolás, San Miguel",
        13.4747300,
        -88.1810500,
        "+503 2661-5720",
        "07:30",
        "17:30",
        "16:00",
    ),
    BranchSeed(
        "IR-LU-01",
        "Impor Repuestos La Unión",
        "La Unión",
        "3.ª Avenida Norte y 1.ª Calle Poniente, barrio Concepción, La Unión",
        13.3381200,
        -87.8442600,
        "+503 2604-2215",
        "07:30",
        "17:00",
        "15:00",
    ),
)

#: Bodega central de la casa matriz y bodega de tienda de cada sucursal (la vitrina sale de ella).
CENTRAL_WAREHOUSE = "IR-CENTRAL"


def store_warehouse(branch_code: str) -> str:
    return f"IR-BOD-{branch_code.removeprefix('IR-').removesuffix('-01')}"


DEPARTMENTS: tuple[tuple[str, str | None, str], ...] = (
    ("Gerencia General", None, "Dirección de la empresa y de sus sucursales."),
    ("Ventas y Mostrador", "Gerencia General", "Atención al cliente, cotizaciones y ventas."),
    (
        "Compras e Importaciones",
        "Gerencia General",
        "Compras locales e importaciones de repuestos.",
    ),
    ("Bodega y Logística", "Gerencia General", "Recepción, almacenaje y despacho a sucursales."),
    ("Finanzas y Contabilidad", "Gerencia General", "Facturación, cobros, libros de IVA y costos."),
    ("Talento Humano", "Gerencia General", "Contratación y desarrollo del personal."),
    ("Tecnología", "Gerencia General", "Sistemas y soporte."),
)


@dataclass(frozen=True, slots=True)
class EmployeeSeed:
    code: str
    first: str
    last: str
    department: str
    position: str
    branch: str
    username: str | None = None
    role: str | None = None
    all_branches: bool = False


EMPLOYEES: tuple[EmployeeSeed, ...] = (
    EmployeeSeed(
        "IR-0001",
        "Carlos Antonio",
        "Reyes Villatoro",
        "Gerencia General",
        "Gerente General",
        HQ,
        "carlos.reyes",
        "SUPER_ADMIN",
        True,
    ),
    EmployeeSeed(
        "IR-0002",
        "Karla Patricia",
        "Benítez Romero",
        "Finanzas y Contabilidad",
        "Contadora General",
        HQ,
        "karla.benitez",
        "CONTABILIDAD Y FINANZAS",
        True,
    ),
    EmployeeSeed(
        "IR-0003",
        "José Mauricio",
        "Lazo Fuentes",
        "Compras e Importaciones",
        "Jefe de Compras",
        HQ,
        "mauricio.lazo",
        "JEFE DE COMPRAS",
        True,
    ),
    EmployeeSeed(
        "IR-0004",
        "Ana Gabriela",
        "Portillo Zelaya",
        "Compras e Importaciones",
        "Analista de Compras",
        HQ,
        "gabriela.portillo",
        "ANALISTA DE COMPRAS",
        True,
    ),
    EmployeeSeed(
        "IR-0005",
        "Wilfredo Ernesto",
        "Chicas Hernández",
        "Bodega y Logística",
        "Jefe de Bodega Central",
        HQ,
        "wilfredo.chicas",
        "JEFE DE ALMACÉN",
        True,
    ),
    EmployeeSeed(
        "IR-0006",
        "Sandra Elizabeth",
        "Amaya Canales",
        "Talento Humano",
        "Coordinadora de Talento Humano",
        HQ,
        "sandra.amaya",
        "RECURSOS_HUMANOS",
        True,
    ),
    EmployeeSeed(
        "IR-0007",
        "Óscar Armando",
        "Velásquez Ruiz",
        "Ventas y Mostrador",
        "Gerente de Sucursal",
        HQ,
        "oscar.velasquez",
        "GERENTE DE SUCURSAL",
    ),
    EmployeeSeed(
        "IR-0008",
        "Luis Fernando",
        "Argueta Mejía",
        "Ventas y Mostrador",
        "Asesor de Ventas",
        HQ,
        "luis.argueta",
        "VENDEDOR DE MOSTRADOR",
    ),
    EmployeeSeed(
        "IR-0009",
        "Jonathan Alexis",
        "Rivera Guevara",
        "Ventas y Mostrador",
        "Asesor de Ventas",
        HQ,
        "jonathan.rivera",
        "VENDEDOR DE MOSTRADOR",
    ),
    EmployeeSeed(
        "IR-0010",
        "Mario Ernesto",
        "Ventura Saravia",
        "Bodega y Logística",
        "Repartidor",
        HQ,
    ),
    EmployeeSeed(
        "IR-0011",
        "Kevin Alexander",
        "Sorto Medrano",
        "Bodega y Logística",
        "Auxiliar de Bodega",
        HQ,
    ),
    EmployeeSeed(
        "IR-0012",
        "Ricardo Ismael",
        "Ayala Parada",
        "Tecnología",
        "Encargado de Sistemas",
        HQ,
        "ricardo.ayala",
        "ADMINISTRADOR",
        True,
    ),
    EmployeeSeed(
        "IR-0021",
        "Marta Lidia",
        "Hernández Cruz",
        "Ventas y Mostrador",
        "Gerente de Sucursal",
        "IR-USU-01",
        "marta.hernandez",
        "GERENTE DE SUCURSAL",
    ),
    EmployeeSeed(
        "IR-0022",
        "Edwin Rolando",
        "Martínez Pérez",
        "Ventas y Mostrador",
        "Asesor de Ventas",
        "IR-USU-01",
        "edwin.martinez",
        "VENDEDOR DE MOSTRADOR",
    ),
    EmployeeSeed(
        "IR-0023",
        "Douglas Enrique",
        "Lovo Castro",
        "Bodega y Logística",
        "Auxiliar de Bodega",
        "IR-USU-01",
    ),
    EmployeeSeed(
        "IR-0031",
        "René Alberto",
        "Quintanilla Ramos",
        "Ventas y Mostrador",
        "Gerente de Sucursal",
        "IR-SM-01",
        "rene.quintanilla",
        "GERENTE DE SUCURSAL",
    ),
    EmployeeSeed(
        "IR-0032",
        "Yesenia Marisol",
        "Flores Granados",
        "Ventas y Mostrador",
        "Asesora de Ventas",
        "IR-SM-01",
        "yesenia.flores",
        "VENDEDOR DE MOSTRADOR",
    ),
    EmployeeSeed(
        "IR-0033",
        "Franklin Josué",
        "Umaña Sánchez",
        "Bodega y Logística",
        "Repartidor",
        "IR-SM-01",
    ),
    EmployeeSeed(
        "IR-0041",
        "Iris Carolina",
        "Molina Bonilla",
        "Ventas y Mostrador",
        "Gerente de Sucursal",
        "IR-LU-01",
        "iris.molina",
        "GERENTE DE SUCURSAL",
    ),
    EmployeeSeed(
        "IR-0042",
        "Nelson Geovanny",
        "Pineda Orellana",
        "Ventas y Mostrador",
        "Asesor de Ventas",
        "IR-LU-01",
        "nelson.pineda",
        "VENDEDOR DE MOSTRADOR",
    ),
)

#: Rol de ventas propio de la empresa (además de los de bodega, compras y auditoría).
SALES_ROLE = (
    "VENDEDOR DE MOSTRADOR",
    "Atiende clientes, cotiza, crea pedidos, factura y registra cobros de su sucursal.",
    (
        "branches.view",
        "products:read",
        "inventory:read",
        "price_lists:read",
        "sales:read",
        "sales:manage",
        "sales:confirm",
        "sales_customers:read",
        "sales_customers:manage",
        "sales_quotations:read",
        "sales_quotations:manage",
        "sales_quotations:convert",
        "sales_deliveries:read",
        "sales_deliveries:confirm",
        "sales_invoices:read",
        "sales_invoices:issue",
        "sales_receivables:read",
        "sales_receivables:collect",
        "sales_returns:read",
    ),
)

#: Contabilidad: libros de IVA, cuentas por cobrar, análisis, costos y valuación (solo lectura de
#: compras e inventario).
ACCOUNTING_ROLE = (
    "CONTABILIDAD Y FINANZAS",
    "Libros de IVA, cobros, análisis comercial, costos y valuación de inventario.",
    (
        "companies.view",
        "branches.view",
        "products:read",
        "suppliers:read",
        "purchase_orders:read",
        "purchases:read",
        "retaceos:read",
        "inventory:read",
        "inventory:valuation",
        "sales:read",
        "sales_customers:read",
        "sales_invoices:read",
        "sales_receivables:read",
        "sales_receivables:collect",
        "sales_returns:read",
        "sales_analytics:read",
        "sales_costs:read",
        "fiscal_books:read",
        "fiscal_books:manage",
        "fiscal_settings:read",
        "fleet:read",
        "fleet:costs",
        "audit_log:read",
        "logs.view",
    ),
)


#: Cajero y supervisor de la caja de Santa Rosa de Lima (roles de sistema del POS).
@dataclass(frozen=True, slots=True)
class PosPerson:
    username: str
    role: str
    first_name: str
    last_name: str
    position: str
    employee_code: str


POS_CASHIER = PosPerson(
    "caja.santarosa",
    "CAJERO",
    "Daniela Beatriz",
    "Cruz Alvarenga",
    "Cajera",
    "IR-POS-01",
)
POS_SUPERVISOR = PosPerson(
    "supervisor.santarosa",
    "SUPERVISOR_TIENDA",
    "Héctor Manuel",
    "Guzmán Romero",
    "Supervisor de tienda",
    "IR-POS-02",
)
#: Cajeros de las cajas de taller y de mayoreo de la casa matriz (paso ``pos_history``).
POS_EXTRA_CASHIERS = (
    PosPerson(
        "caja2.santarosa",
        "CAJERO",
        "Karla Yamileth",
        "Portillo Rivas",
        "Cajera",
        "IR-POS-03",
    ),
    PosPerson(
        "caja3.santarosa",
        "CAJERO",
        "José Alfredo",
        "Mejía Henríquez",
        "Cajero",
        "IR-POS-04",
    ),
)

# ------------------------------------------------------------------------------------- catálogo

#: Fotos de Wikimedia Commons por tipo de repuesto (nombre del archivo).
PHOTOS: dict[str, str] = {
    "oil_filter": "Engine oil filter cutaway.JPG",
    "air_filter": "Ram air cleaner.jpg",
    "fuel_filter": "Fuel filter.jpg",
    "brake_pad": "Brake pad.jpg",
    "brake_disc": "2020 Chevrolet Bolt EV front disc brake 1.jpg",
    "tie_rod": "Tie rod end.jpeg",
    "spark_plug": "Spark plug.jpg",
    "spark_plugs": "Engine spark plugs.jpg",
    "timing_belt": "Timing belt.jpg",
    "clutch": "Clutch Kit (553673775).jpg",
    "battery": "Car battery.jpg",
    "bulb": "Philips Xtreme Power headlight bulb.JPG",
    "motor_oil": "Motor oil bottles variousbrands.jpg",
}


#: Foto de cada repuesto en Wikimedia Commons (licencia libre), de la marca cuando la hay.
PRODUCT_PHOTOS: dict[str, str] = {
    "ACC-PLU-001": "Used Michelin 8019 windshield wiper blade tip.jpg",
    "ACC-PLU-002": "Old car parked in garage with dusty windshield and wiper blade during the daytime.jpg",
    "ELE-BAT-001": "Batería de marca LTH 01.jpg",
    "ELE-BAT-002": "Bosch battery in Mercedes-250S.jpg",
    "ELE-BOM-001": "Philips Xtreme Power headlight bulb.JPG",
    "ELE-BOM-002": "H7 IMG 1246.JPG",
    "FIL-ACE-001": "Bosch Oil Filter.JPG",
    "FIL-ACE-002": "Framoilfilterassortment.JPG",
    "FIL-ACE-003": "Engine oil filter cutaway.JPG",
    "FIL-AIR-001": "2014 Filtr powietrza DEMCiflex.jpg",
    "FIL-AIR-002": "Air filter for Toyota 1KR-FE.jpg",
    "FIL-CAB-001": "Autobacs Pro Air conditioner filter H-0001.jpg",
    "FIL-COM-001": "Fuel filter.jpg",
    "FRE-DIS-001": "Brembo Disc brake.jpg",
    "FRE-LIQ-001": "Líquido para frenos Bardahl DOT 3, 350cc.jpg",
    "FRE-PAS-001": "Performance Disk Brake Pads.jpg",
    "FRE-PAS-002": "Brake pad.jpg",
    "FRE-PAS-003": "Brake pad making.jpg",
    "FRE-ZAP-001": "Brake shoes.jpg",
    "LLA-AUT-001": "2017-09-28 (609) Bridgestone Ecopia EP150 185-60 R 15 84 H tire at Bahnhof Tullnerfeld.jpg",
    "LLA-AUT-002": "Toyota Wheel with Goodyear Assurance Tire.jpg",
    "LLA-PIC-001": "Toyota Wheel with Michelin LTX Trail Tire.jpg",
    "LUB-MOT-001": "Castrol gtx motoroil.jpg",
    "LUB-MOT-002": "Motor oil.JPG",
    "LUB-MOT-003": "Valvoline max motoroil.jpg",
    "LUB-MOT-004": "Motor oil bottles variousbrands.jpg",
    "LUB-REF-001": "Prestone antifreeze products on shelf at Walmart.jpg",
    "LUB-TRA-001": "Automatic transmission fluid - ATF - Automatikgetriebeöl IMG 6732.jpg",
    "MOT-BAN-001": "Keilrippenriemen Servopumpe Spannrollen VW T4 IMG 20160922 135213.jpg",
    "MOT-BOM-001": "Kuehlmittelpumpe Suzuki G10A.jpg",
    "MOT-BUJ-001": "NGK-plugs.jpg",
    "MOT-BUJ-002": "Spark plug.jpg",
    "MOT-DIS-001": "Timing belt.jpg",
    "MOT-EMB-001": "Clutch Kit (553673775).jpg",
    "SUS-AMO-001": "Shock absorber.png",
    "SUS-AMO-002": "Damper 1.jpg",
    "SUS-BUJ-001": "Silentblock 500 1.jpg",
    "SUS-ROT-001": "New upper and lower ball joints, tie rod ends, boots, shocks and brake pads. (3517829024).jpg",
    "SUS-TER-001": "Tie rod end.jpeg",
}


def commons_url(file_name: str) -> str:
    name = quote(file_name.replace(" ", "_"))
    return f"https://commons.wikimedia.org/wiki/Special:FilePath/{name}?width=600"


def photo_url(key: str) -> str:
    name = quote(PHOTOS[key].replace(" ", "_"))
    return f"https://commons.wikimedia.org/wiki/Special:FilePath/{name}?width=600"


CATEGORIES: dict[str, tuple[str, dict[str, str]]] = {
    "Filtros": (
        "Filtros de aceite, aire, combustible y cabina.",
        {
            "Filtros de aceite": "Para motores de gasolina y diésel.",
            "Filtros de aire": "Elementos de aire de motor.",
            "Filtros de combustible": "Gasolina y diésel.",
            "Filtros de cabina": "Aire acondicionado y ventilación.",
        },
    ),
    "Frenos": (
        "Pastillas, discos, zapatas y líquido de frenos.",
        {
            "Pastillas de freno": "Delanteras y traseras.",
            "Discos de freno": "Discos ventilados y sólidos.",
            "Zapatas de freno": "Frenos de tambor.",
            "Líquido de frenos": "DOT 3 y DOT 4.",
        },
    ),
    "Suspensión y dirección": (
        "Amortiguadores, rótulas, terminales y bujes.",
        {
            "Amortiguadores": "Delanteros y traseros.",
            "Rótulas y terminales": "Rótulas, terminales y axiales.",
            "Bujes": "Bujes de barra y de tijera.",
        },
    ),
    "Motor": (
        "Encendido, distribución, enfriamiento y embrague.",
        {
            "Encendido": "Bujías y cables.",
            "Distribución y bandas": "Kits de distribución y bandas de accesorios.",
            "Enfriamiento": "Bombas de agua y termostatos.",
            "Embrague": "Kits de embrague.",
        },
    ),
    "Sistema eléctrico": (
        "Baterías e iluminación.",
        {"Baterías": "Baterías de 12 V.", "Iluminación": "Bombillos halógenos y LED."},
    ),
    "Lubricantes y químicos": (
        "Aceites de motor y transmisión, refrigerantes.",
        {
            "Aceite de motor": "Mineral, semisintético y sintético.",
            "Aceite de transmisión": "ATF y engranajes.",
            "Refrigerantes": "Anticongelante y refrigerante listo para usar.",
        },
    ),
    "Llantas": (
        "Llantas para automóvil, pickup y SUV.",
        {"Llantas de automóvil": "Rin 14 a 16.", "Llantas de pickup y SUV": "Rin 15 a 17."},
    ),
    "Accesorios": (
        "Plumillas y accesorios de mantenimiento.",
        {"Plumillas": "Limpiaparabrisas."},
    ),
}


@dataclass(frozen=True, slots=True)
class PartSeed:
    sku: str
    name: str
    brand: str
    category: str
    subcategory: str
    #: Costo de compra por unidad, sin IVA.
    cost: Decimal
    #: Precio de mostrador por unidad, con IVA.
    price: Decimal
    #: Vehículos o medida a la que aplica.
    fits: str
    weight_kg: Decimal
    volume_m3: Decimal
    photo: str | None = None
    #: Unidades que trae una caja del proveedor (una unidad logística al recibir).
    pack: int = 10
    keywords: tuple[str, ...] = ()
    original_code: str | None = None

    @property
    def image_url(self) -> str | None:
        if self.sku in PRODUCT_PHOTOS:
            return commons_url(PRODUCT_PHOTOS[self.sku])
        return photo_url(self.photo) if self.photo else None


PARTS: tuple[PartSeed, ...] = (
    # Filtros
    PartSeed(
        "FIL-ACE-001",
        "Filtro de aceite Bosch 3330",
        "Bosch",
        "Filtros",
        "Filtros de aceite",
        D("3.10"),
        D("5.95"),
        "Toyota Hilux, Corolla, Yaris, RAV4",
        D("0.30"),
        D("0.0012"),
        "oil_filter",
        24,
        ("filtro", "aceite", "toyota"),
        "0986AF3330",
    ),
    PartSeed(
        "FIL-ACE-002",
        "Filtro de aceite Fram PH3614",
        "Fram",
        "Filtros",
        "Filtros de aceite",
        D("2.85"),
        D("5.50"),
        "Nissan Sentra, Mazda 3, Hyundai Accent",
        D("0.28"),
        D("0.0011"),
        "oil_filter",
        24,
        ("filtro", "aceite", "nissan", "mazda"),
        "PH3614",
    ),
    PartSeed(
        "FIL-ACE-003",
        "Filtro de aceite Wix 51348",
        "Wix",
        "Filtros",
        "Filtros de aceite",
        D("3.60"),
        D("6.75"),
        "Mitsubishi L200, Nissan Frontier diésel",
        D("0.36"),
        D("0.0014"),
        "oil_filter",
        24,
        ("filtro", "aceite", "diesel"),
        "51348",
    ),
    PartSeed(
        "FIL-AIR-001",
        "Filtro de aire Sakura A-1181",
        "Sakura",
        "Filtros",
        "Filtros de aire",
        D("7.80"),
        D("14.50"),
        "Toyota Hilux 2.5 y 3.0 diésel",
        D("0.45"),
        D("0.0080"),
        "air_filter",
        12,
        ("filtro", "aire", "hilux"),
        "A-1181",
    ),
    PartSeed(
        "FIL-AIR-002",
        "Filtro de aire Mann C 26 003",
        "Mann-Filter",
        "Filtros",
        "Filtros de aire",
        D("9.40"),
        D("17.25"),
        "Nissan Frontier NP300",
        D("0.50"),
        D("0.0085"),
        "air_filter",
        12,
        ("filtro", "aire", "frontier"),
        "C26003",
    ),
    PartSeed(
        "FIL-COM-001",
        "Filtro de combustible diésel Bosch",
        "Bosch",
        "Filtros",
        "Filtros de combustible",
        D("11.20"),
        D("20.50"),
        "Toyota Hilux y Fortuner 2KD/1KD",
        D("0.40"),
        D("0.0015"),
        "fuel_filter",
        12,
        ("filtro", "diesel", "combustible"),
    ),
    PartSeed(
        "FIL-CAB-001",
        "Filtro de cabina Denso DCC-1009",
        "Denso",
        "Filtros",
        "Filtros de cabina",
        D("6.10"),
        D("11.75"),
        "Toyota Corolla, Yaris, Hilux",
        D("0.20"),
        D("0.0030"),
        "air_filter",
        20,
        ("filtro", "cabina", "aire acondicionado"),
        "DCC-1009",
    ),
    # Frenos
    PartSeed(
        "FRE-PAS-001",
        "Pastillas de freno delanteras Brembo",
        "Brembo",
        "Frenos",
        "Pastillas de freno",
        D("24.00"),
        D("43.90"),
        "Toyota Hilux 2005-2015",
        D("1.60"),
        D("0.0020"),
        "brake_pad",
        10,
        ("pastillas", "frenos", "hilux"),
        "P83096",
    ),
    PartSeed(
        "FRE-PAS-002",
        "Pastillas de freno Akebono ProACT",
        "Akebono",
        "Frenos",
        "Pastillas de freno",
        D("19.50"),
        D("35.50"),
        "Nissan Sentra B16 y B17",
        D("1.20"),
        D("0.0018"),
        "brake_pad",
        10,
        ("pastillas", "frenos", "sentra"),
        "ACT815",
    ),
    PartSeed(
        "FRE-PAS-003",
        "Pastillas de freno Bosch QuietCast",
        "Bosch",
        "Frenos",
        "Pastillas de freno",
        D("21.00"),
        D("38.50"),
        "Honda Civic, CR-V",
        D("1.30"),
        D("0.0018"),
        "brake_pad",
        10,
        ("pastillas", "frenos", "honda"),
        "BC914",
    ),
    PartSeed(
        "FRE-DIS-001",
        "Disco de freno delantero Brembo",
        "Brembo",
        "Frenos",
        "Discos de freno",
        D("29.50"),
        D("54.00"),
        "Toyota Corolla 2009-2019",
        D("6.50"),
        D("0.0090"),
        "brake_disc",
        4,
        ("disco", "frenos", "corolla"),
        "09.A913.11",
    ),
    PartSeed(
        "FRE-ZAP-001",
        "Zapatas de freno traseras Bosch",
        "Bosch",
        "Frenos",
        "Zapatas de freno",
        D("16.80"),
        D("30.75"),
        "Nissan Frontier, Toyota Hilux",
        D("2.10"),
        D("0.0040"),
        "brake_pad",
        8,
        ("zapatas", "frenos", "tambor"),
    ),
    PartSeed(
        "FRE-LIQ-001",
        "Líquido de frenos Bosch DOT 4 (500 ml)",
        "Bosch",
        "Frenos",
        "Líquido de frenos",
        D("4.20"),
        D("7.95"),
        "Uso general, DOT 4",
        D("0.60"),
        D("0.0007"),
        None,
        24,
        ("liquido", "frenos", "dot4"),
    ),
    # Suspensión y dirección
    PartSeed(
        "SUS-AMO-001",
        "Amortiguador delantero KYB Excel-G",
        "KYB",
        "Suspensión y dirección",
        "Amortiguadores",
        D("38.00"),
        D("69.50"),
        "Toyota Hilux 4x2 2005-2015",
        D("3.20"),
        D("0.0100"),
        None,
        4,
        ("amortiguador", "kyb", "hilux"),
        "341366",
    ),
    PartSeed(
        "SUS-AMO-002",
        "Amortiguador trasero Monroe OESpectrum",
        "Monroe",
        "Suspensión y dirección",
        "Amortiguadores",
        D("33.50"),
        D("61.25"),
        "Nissan Frontier D22 y NP300",
        D("2.90"),
        D("0.0095"),
        None,
        4,
        ("amortiguador", "monroe", "frontier"),
        "37280",
    ),
    PartSeed(
        "SUS-ROT-001",
        "Rótula inferior 555 SB-3882",
        "555",
        "Suspensión y dirección",
        "Rótulas y terminales",
        D("14.20"),
        D("26.50"),
        "Toyota Hilux 4x4",
        D("0.90"),
        D("0.0012"),
        "tie_rod",
        10,
        ("rotula", "555", "hilux"),
        "SB-3882",
    ),
    PartSeed(
        "SUS-TER-001",
        "Terminal de dirección Moog ES800",
        "Moog",
        "Suspensión y dirección",
        "Rótulas y terminales",
        D("12.40"),
        D("22.75"),
        "Nissan Sentra, Tiida",
        D("0.70"),
        D("0.0010"),
        "tie_rod",
        10,
        ("terminal", "direccion", "moog"),
        "ES800",
    ),
    PartSeed(
        "SUS-BUJ-001",
        "Bujes de barra estabilizadora 555 (par)",
        "555",
        "Suspensión y dirección",
        "Bujes",
        D("6.30"),
        D("11.90"),
        "Toyota Hilux, Corolla",
        D("0.25"),
        D("0.0005"),
        None,
        20,
        ("bujes", "estabilizadora"),
    ),
    # Motor
    PartSeed(
        "MOT-BUJ-001",
        "Bujía NGK Iridium IX",
        "NGK",
        "Motor",
        "Encendido",
        D("7.10"),
        D("12.95"),
        "Gasolina: Toyota, Nissan, Honda, Hyundai",
        D("0.06"),
        D("0.0001"),
        "spark_plug",
        40,
        ("bujia", "ngk", "iridium"),
        "BKR6EIX",
    ),
    PartSeed(
        "MOT-BUJ-002",
        "Bujía Denso Platinum TT",
        "Denso",
        "Motor",
        "Encendido",
        D("4.90"),
        D("8.95"),
        "Gasolina: Toyota, Mazda, Kia",
        D("0.06"),
        D("0.0001"),
        "spark_plugs",
        40,
        ("bujia", "denso", "platino"),
        "PK20TT",
    ),
    PartSeed(
        "MOT-DIS-001",
        "Kit de distribución Gates",
        "Gates",
        "Motor",
        "Distribución y bandas",
        D("68.00"),
        D("124.50"),
        "Mitsubishi L200 2.5 diésel",
        D("2.40"),
        D("0.0060"),
        "timing_belt",
        4,
        ("kit", "distribucion", "gates", "l200"),
        "TCK1504",
    ),
    PartSeed(
        "MOT-BAN-001",
        "Banda de accesorios Gates Micro-V",
        "Gates",
        "Motor",
        "Distribución y bandas",
        D("9.80"),
        D("17.95"),
        "Toyota Hilux, Nissan Frontier",
        D("0.30"),
        D("0.0008"),
        "timing_belt",
        20,
        ("banda", "gates", "alternador"),
        "K060923",
    ),
    PartSeed(
        "MOT-BOM-001",
        "Bomba de agua Aisin WPT-190",
        "Aisin",
        "Motor",
        "Enfriamiento",
        D("41.50"),
        D("75.90"),
        "Toyota Hilux 2KD y 1KD",
        D("2.80"),
        D("0.0050"),
        None,
        6,
        ("bomba", "agua", "aisin"),
        "WPT-190",
    ),
    PartSeed(
        "MOT-EMB-001",
        "Kit de embrague Exedy",
        "Exedy",
        "Motor",
        "Embrague",
        D("118.00"),
        D("215.00"),
        "Nissan Frontier NP300 2.5",
        D("8.50"),
        D("0.0250"),
        "clutch",
        2,
        ("embrague", "clutch", "exedy"),
        "NSK2035",
    ),
    # Sistema eléctrico
    PartSeed(
        "ELE-BAT-001",
        "Batería LTH 42-500 (12 V, 500 CCA)",
        "LTH",
        "Sistema eléctrico",
        "Baterías",
        D("72.00"),
        D("129.00"),
        "Automóviles compactos y sedanes",
        D("12.50"),
        D("0.0120"),
        "battery",
        2,
        ("bateria", "lth", "12v"),
        "L-42-500",
    ),
    PartSeed(
        "ELE-BAT-002",
        "Batería Bosch S4 24-600 (12 V, 600 CCA)",
        "Bosch",
        "Sistema eléctrico",
        "Baterías",
        D("85.00"),
        D("152.00"),
        "Pickups y SUV",
        D("15.80"),
        D("0.0150"),
        "battery",
        2,
        ("bateria", "bosch", "pickup"),
        "S4-24-600",
    ),
    PartSeed(
        "ELE-BOM-001",
        "Bombillos Philips H4 X-tremeVision (par)",
        "Philips",
        "Sistema eléctrico",
        "Iluminación",
        D("14.50"),
        D("26.90"),
        "Faros H4 de 12 V",
        D("0.12"),
        D("0.0004"),
        "bulb",
        20,
        ("bombillo", "h4", "philips"),
        "12342XV",
    ),
    PartSeed(
        "ELE-BOM-002",
        "Bombillo Hella H7 Standard",
        "Hella",
        "Sistema eléctrico",
        "Iluminación",
        D("5.20"),
        D("9.75"),
        "Faros H7 de 12 V",
        D("0.05"),
        D("0.0002"),
        "bulb",
        30,
        ("bombillo", "h7", "hella"),
        "8GH007157-121",
    ),
    # Lubricantes
    PartSeed(
        "LUB-MOT-001",
        "Aceite Castrol GTX 20W-50 (galón)",
        "Castrol",
        "Lubricantes y químicos",
        "Aceite de motor",
        D("17.80"),
        D("31.50"),
        "Motores de gasolina con kilometraje",
        D("3.60"),
        D("0.0045"),
        "motor_oil",
        6,
        ("aceite", "castrol", "20w50"),
    ),
    PartSeed(
        "LUB-MOT-002",
        "Aceite Mobil Delvac 15W-40 diésel (galón)",
        "Mobil",
        "Lubricantes y químicos",
        "Aceite de motor",
        D("19.20"),
        D("34.25"),
        "Motores diésel de pickup y camión",
        D("3.60"),
        D("0.0045"),
        "motor_oil",
        6,
        ("aceite", "mobil", "diesel", "15w40"),
    ),
    PartSeed(
        "LUB-MOT-003",
        "Aceite Valvoline MaxLife 10W-30 (cuarto)",
        "Valvoline",
        "Lubricantes y químicos",
        "Aceite de motor",
        D("5.60"),
        D("9.95"),
        "Motores de gasolina de alto kilometraje",
        D("0.95"),
        D("0.0012"),
        "motor_oil",
        12,
        ("aceite", "valvoline", "10w30"),
    ),
    PartSeed(
        "LUB-MOT-004",
        "Aceite Shell Helix HX7 5W-30 (cuarto)",
        "Shell",
        "Lubricantes y químicos",
        "Aceite de motor",
        D("6.40"),
        D("11.50"),
        "Motores de gasolina modernos",
        D("0.95"),
        D("0.0012"),
        "motor_oil",
        12,
        ("aceite", "shell", "5w30"),
    ),
    PartSeed(
        "LUB-TRA-001",
        "Aceite de transmisión Castrol ATF Dexron VI (cuarto)",
        "Castrol",
        "Lubricantes y químicos",
        "Aceite de transmisión",
        D("6.80"),
        D("12.25"),
        "Transmisiones automáticas",
        D("0.95"),
        D("0.0012"),
        "motor_oil",
        12,
        ("aceite", "transmision", "atf"),
    ),
    PartSeed(
        "LUB-REF-001",
        "Refrigerante Prestone 50/50 (galón)",
        "Prestone",
        "Lubricantes y químicos",
        "Refrigerantes",
        D("9.90"),
        D("17.95"),
        "Todo tipo de vehículo",
        D("4.00"),
        D("0.0045"),
        None,
        6,
        ("refrigerante", "anticongelante", "prestone"),
    ),
    # Llantas
    PartSeed(
        "LLA-AUT-001",
        "Llanta Bridgestone Ecopia 185/65 R15",
        "Bridgestone",
        "Llantas",
        "Llantas de automóvil",
        D("58.00"),
        D("98.00"),
        "Rin 15: Yaris, Sentra, Accent",
        D("8.20"),
        D("0.0450"),
        None,
        4,
        ("llanta", "185/65", "r15"),
    ),
    PartSeed(
        "LLA-AUT-002",
        "Llanta Goodyear Assurance 195/65 R15",
        "Goodyear",
        "Llantas",
        "Llantas de automóvil",
        D("62.00"),
        D("105.00"),
        "Rin 15: Corolla, Civic",
        D("8.60"),
        D("0.0480"),
        None,
        4,
        ("llanta", "195/65", "r15"),
    ),
    PartSeed(
        "LLA-PIC-001",
        "Llanta Michelin LTX Force 265/70 R16",
        "Michelin",
        "Llantas",
        "Llantas de pickup y SUV",
        D("112.00"),
        D("189.00"),
        "Rin 16: Hilux, Frontier, L200",
        D("14.50"),
        D("0.0900"),
        None,
        4,
        ("llanta", "265/70", "r16", "pickup"),
    ),
    # Accesorios
    PartSeed(
        "ACC-PLU-001",
        'Plumilla Bosch Aerotwin 22"',
        "Bosch",
        "Accesorios",
        "Plumillas",
        D("8.60"),
        D("15.50"),
        "Universal, 22 pulgadas",
        D("0.25"),
        D("0.0010"),
        None,
        20,
        ("plumilla", "limpiaparabrisas", "bosch"),
    ),
    PartSeed(
        "ACC-PLU-002",
        'Plumilla Bosch Icon 18"',
        "Bosch",
        "Accesorios",
        "Plumillas",
        D("7.20"),
        D("12.95"),
        "Universal, 18 pulgadas",
        D("0.22"),
        D("0.0009"),
        None,
        20,
        ("plumilla", "limpiaparabrisas", "bosch"),
    ),
)
PARTS_BY_SKU: dict[str, PartSeed] = {part.sku: part for part in PARTS}


def wholesale_price(part: PartSeed) -> Decimal:
    """Precio de taller (sin IVA): 12 % menos que mostrador antes de IVA."""
    return (part.price / D("1.13") * D("0.88")).quantize(D("0.01"))


# ------------------------------------------------------------------------------------ proveedores


@dataclass(frozen=True, slots=True)
class SupplierSeed:
    code: str
    name: str
    legal_name: str
    address: str
    phone: str
    nit: str
    nrc: str
    #: Categorías del catálogo que surte.
    categories: tuple[str, ...]
    payment_terms: str = "Crédito 30 días"
    delivery_days: int = 5


SUPPLIERS: tuple[SupplierSeed, ...] = (
    SupplierSeed(
        "PROV-IR-001",
        "Distribuidora Automotriz del Pacífico",
        "Distribuidora Automotriz del Pacífico, S.A. de C.V.",
        "Bulevar del Ejército Nacional km 5, Soyapango, San Salvador",
        "+503 2277-4100",
        "0000-120398-101-3",
        "000210-5",
        ("Filtros", "Frenos", "Accesorios"),
    ),
    SupplierSeed(
        "PROV-IR-002",
        "Importadora Centroamericana de Repuestos",
        "Importadora Centroamericana de Repuestos, S.A. de C.V.",
        "Carretera Panamericana km 138, San Miguel",
        "+503 2669-3300",
        "0000-050605-102-1",
        "000318-2",
        ("Suspensión y dirección", "Motor"),
        delivery_days=8,
    ),
    SupplierSeed(
        "PROV-IR-003",
        "Lubricantes y Llantas de Oriente",
        "Lubricantes y Llantas de Oriente, S.A. de C.V.",
        "Avenida Roosevelt Norte No. 900, San Miguel",
        "+503 2660-7710",
        "0000-221109-103-6",
        "000427-9",
        ("Lubricantes y químicos", "Llantas"),
        payment_terms="Crédito 15 días",
        delivery_days=3,
    ),
    SupplierSeed(
        "PROV-IR-004",
        "Baterías y Electricidad Automotriz",
        "Baterías y Electricidad Automotriz, S.A. de C.V.",
        "Calle Arce No. 1520, San Salvador",
        "+503 2221-0950",
        "0000-300811-104-8",
        "000536-7",
        ("Sistema eléctrico",),
        payment_terms="Contado",
        delivery_days=4,
    ),
)


def supplier_for(category: str) -> SupplierSeed:
    return next(item for item in SUPPLIERS if category in item.categories)


# --------------------------------------------------------------------------------------- clientes


@dataclass(frozen=True, slots=True)
class CustomerSeed:
    code: str
    kind: str  # taxpayer | final
    name: str
    district: str
    document: str
    commercial_name: str | None = None
    nrc: str | None = None
    activity: str | None = None
    address: str | None = None
    phone: str | None = None
    email: str | None = None
    credit_days: int = 0
    credit_limit: Decimal | None = None
    wholesale: bool = False
    discount: Decimal = D("0")  # noqa: RUF009 - Decimal es inmutable


CUSTOMERS: tuple[CustomerSeed, ...] = (
    CustomerSeed(
        "CLI-IR-001",
        "taxpayer",
        "Taller Mecánico Hermanos Ventura, S.A. de C.V.",
        "Santa Rosa de Lima",
        "0000-110510-101-2",
        "Taller Hermanos Ventura",
        "000901-1",
        "45201",
        "Carretera a El Amatillo km 178, Santa Rosa de Lima",
        "2641-1180",
        "compras@tallerventura.example",
        30,
        D("2500.00"),
        True,
        D("3"),
    ),
    CustomerSeed(
        "CLI-IR-002",
        "taxpayer",
        "Transportes Rápidos de Oriente, S.A. de C.V.",
        "San Miguel",
        "0000-150812-102-5",
        "Transportes Rápidos de Oriente",
        "000902-8",
        "49232",
        "Carretera Ruta Militar km 141, San Miguel",
        "2661-2290",
        "flota@transportesoriente.example",
        30,
        D("5000.00"),
        True,
    ),
    CustomerSeed(
        "CLI-IR-003",
        "taxpayer",
        "Autoservicio La Frontera, S.A. de C.V.",
        "La Unión",
        "0000-031014-103-9",
        "Autoservicio La Frontera",
        "000903-6",
        "45201",
        "Barrio Concepción, La Unión",
        "2604-1155",
        "administracion@lafrontera.example",
        15,
        D("1500.00"),
        True,
    ),
    CustomerSeed(
        "CLI-IR-004",
        "taxpayer",
        "Agrícola San Francisco, S.A. de C.V.",
        "Usulután",
        "0000-200616-104-4",
        "Agrícola San Francisco",
        "000904-3",
        "01111",
        "Carretera Litoral km 112, Usulután",
        "2624-5500",
        "compras@agricolasf.example",
        30,
        D("3000.00"),
        False,
    ),
    CustomerSeed(
        "CLI-IR-005",
        "taxpayer",
        "Lubricentro El Piloto, S.A. de C.V.",
        "San Miguel",
        "0000-081118-105-0",
        "Lubricentro El Piloto",
        "000905-1",
        "45201",
        "Avenida Roosevelt Sur No. 45, San Miguel",
        "2661-8890",
        "pedidos@elpiloto.example",
        15,
        D("1200.00"),
        True,
    ),
    CustomerSeed(
        "CLI-IR-006",
        "final",
        "José Roberto Martínez",
        "Santa Rosa de Lima",
        "00000011-2",
        phone="7701-2233",
    ),
    CustomerSeed(
        "CLI-IR-007",
        "final",
        "María de los Ángeles Portillo",
        "San Miguel",
        "00000012-0",
        phone="7702-3344",
        email="maportillo@correo.example",
    ),
    CustomerSeed(
        "CLI-IR-008", "final", "Francisco Javier Lemus", "Usulután", "00000013-9", phone="7703-4455"
    ),
)

# ------------------------------------------------------------------------------------------ flota


@dataclass(frozen=True, slots=True)
class VehicleSeed:
    code: str
    plate: str
    brand: str
    model: str
    year: int
    #: Tipo de vehículo del catálogo de flota.
    kind: str
    fuel_type: str
    capacity_kg: int
    branch: str
    driver_code: str
    license_class: str
    odometer_km: int
    notes: str
    #: Galones por carga, precio por galón y kilómetros entre cargas.
    fuel: tuple[Decimal, Decimal, int]


VEHICLES: tuple[VehicleSeed, ...] = (
    VehicleSeed(
        "VEH-IR-01",
        "P 512-874",
        "Toyota",
        "Hilux 2.4 4x2",
        2021,
        "pickup",
        "diesel",
        1000,
        HQ,
        "IR-0010",
        "liviana",
        68_450,
        "Pickup de reparto a talleres de Santa Rosa de Lima, El Amatillo y Pasaquina.",
        (D("12.5"), D("3.92"), 380),
    ),
    VehicleSeed(
        "VEH-IR-02",
        "C 147-231",
        "Isuzu",
        "NPR 4.3 t",
        2019,
        "dry_box",
        "diesel",
        4300,
        HQ,
        "IR-0011",
        "pesada",
        142_300,
        "Camión de abastecimiento de la bodega central a las sucursales.",
        (D("22.0"), D("3.92"), 420),
    ),
    VehicleSeed(
        "VEH-IR-03",
        "M 108-552",
        "Honda",
        "XR150L",
        2023,
        "motorcycle",
        "gasoline",
        20,
        "IR-SM-01",
        "IR-0033",
        "motocicleta",
        18_920,
        "Motocicleta para entregas rápidas de repuestos en San Miguel.",
        (D("2.8"), D("4.15"), 240),
    ),
)
#: Gasolinera y taller de la flota, con NIT y NRC para el crédito fiscal (CCF).
FLEET_SUPPLIERS: tuple[SupplierSeed, ...] = (
    SupplierSeed(
        "FLOTA-IR-GAS",
        "Estación de Servicio La Ruta Militar",
        "Estación de Servicio La Ruta Militar, S.A. de C.V.",
        "Carretera Ruta Militar km 176, Santa Rosa de Lima",
        "+503 2641-3090",
        "0000-090913-105-2",
        "000611-4",
        (),
    ),
    SupplierSeed(
        "FLOTA-IR-TAL",
        "Taller Diésel de Oriente",
        "Taller Diésel de Oriente, S.A. de C.V.",
        "Barrio El Calvario, Santa Rosa de Lima",
        "+503 2641-2277",
        "0000-171014-106-5",
        "000722-0",
        (),
    ),
)
