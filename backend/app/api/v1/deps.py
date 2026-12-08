"""Dependency providers for the API layer.

Centralising providers here keeps routers thin and makes testing trivial: tests
override a single dependency to swap a real repo for an in-memory fake.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.audit.audit_service import AuditService
from app.application.auth.authenticate_user import AuthenticateUserUseCase
from app.application.auth.get_current_user import GetCurrentUserUseCase
from app.application.auth.logout import LogoutUseCase
from app.application.auth.refresh_token import RefreshTokenUseCase
from app.application.auth.register_user import RegisterUserUseCase
from app.application.customers import CustomerUseCases
from app.application.documents import (
    DocumentGeneralImportService,
    DocumentGeneralService,
    DocumentRecordService,
    DocumentService,
)
from app.application.fiscal import FiscalSettingsUseCases
from app.application.fiscal.email_settings import CompanyEmailSettingsUseCases
from app.application.fiscal.hacienda_credentials import HaciendaCredentialsUseCases
from app.application.fiscal_books.use_cases import FiscalBookUseCases
from app.application.fiscal_periods import FiscalPeriodUseCases
from app.application.fleet.fiscal import FleetFiscalUseCases
from app.application.inventory import InventoryUseCases
from app.application.inventory.kardex_read import InventoryKardexReadUseCases
from app.application.password_policy import PasswordPolicy
from app.application.pos.use_cases import PosUseCases
from app.application.price_lists import PriceListUseCases
from app.application.privacy import PrivacyUseCases
from app.application.product_fiscal import ProductFiscalUseCases
from app.application.purchase_consolidations import (
    PurchaseConsolidationAdjudicationUseCases,
    PurchaseConsolidationUseCases,
)
from app.application.purchase_orders import PurchaseOrderUseCases
from app.application.purchase_orders.expense_documents import (
    PurchaseOrderExpenseDocumentService,
)
from app.application.purchase_quotations import PurchaseQuotationUseCases
from app.application.purchase_quotations.documents import PurchaseQuotationDocumentService
from app.application.purchase_requests import PurchaseRequestUseCases
from app.application.purchases import PurchaseUseCases
from app.application.rbac.check_permission import CheckPermissionUseCase
from app.application.retaceos import RetaceoUseCases
from app.application.retaceos.cost_documents import RetaceoCostDocumentService
from app.application.sales.deliveries import SalesDeliveryService
from app.application.sales.return_fiscal import ReturnFiscalAdjuster
from app.application.sales.returns import SalesReturnService
from app.application.sales.service import SalesService
from app.application.sales_analytics import SalesAnalyticsUseCases
from app.application.sales_discounts import SalesDiscountUseCases
from app.application.sales_documents.pricing import SalesDocumentPricing
from app.application.sales_invoices import SalesInvoiceUseCases
from app.application.sales_invoices.contingency import ContingencyUseCases
from app.application.sales_invoices.emails import SalesInvoiceEmailUseCases
from app.application.sales_invoices.invalidation import FiscalInvalidationUseCases
from app.application.sales_invoices.notes import SalesFiscalNoteUseCases
from app.application.sales_invoices.remission import TransferRemissionUseCases
from app.application.sales_invoices.returns import SalesFiscalReturnUseCases
from app.application.sales_orders import SalesOrderUseCases
from app.application.sales_quotations import SalesQuotationUseCases
from app.application.sales_receivables.collection import SalesCollectionUseCases
from app.application.sales_receivables.use_cases import SalesReceivableUseCases
from app.application.sales_tax import SalesTaxUseCases
from app.core.config import settings
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.domain.entities.user import User
from app.domain.ports.audit_repository import AuditRepository
from app.domain.ports.document_derivative_repository import DocumentDerivativeRepository
from app.domain.ports.document_general_import_repository import DocumentGeneralImportRepository
from app.domain.ports.document_general_repository import DocumentGeneralRepository
from app.domain.ports.document_record_repository import DocumentRecordRepository
from app.domain.ports.document_repository import DocumentRepository
from app.domain.ports.employee_repository import EmployeeRepository
from app.domain.ports.inventory_repository import InventoryRepository
from app.domain.ports.malware_scanner import MalwareScanner
from app.domain.ports.object_storage import ObjectStorage
from app.domain.ports.permission_repository import PermissionRepository
from app.domain.ports.purchase_consolidation_repository import PurchaseConsolidationRepository
from app.domain.ports.purchase_inventory import PurchaseInventoryGateway
from app.domain.ports.purchase_order_expense_document_repository import (
    PurchaseOrderExpenseDocumentRepository,
)
from app.domain.ports.purchase_order_repository import PurchaseOrderRepository
from app.domain.ports.purchase_quotation_document_repository import (
    PurchaseQuotationDocumentRepository,
)
from app.domain.ports.purchase_quotation_repository import PurchaseQuotationRepository
from app.domain.ports.purchase_repository import PurchaseRepository
from app.domain.ports.purchase_request_repository import PurchaseRequestRepository
from app.domain.ports.refresh_token_repository import RefreshTokenRepository
from app.domain.ports.retaceo_repository import RetaceoRepository
from app.domain.ports.role_repository import RoleRepository
from app.domain.ports.sales_credit_repository import SalesCreditRepository
from app.domain.ports.sales_document import SalesCatalog
from app.domain.ports.token_service import TokenService
from app.domain.ports.user_repository import UserRepository
from app.infrastructure.db.session import get_async_session
from app.infrastructure.malware_scanner import ClamAVScanner
from app.infrastructure.object_storage import S3ObjectStorage
from app.infrastructure.repositories import (
    JwtTokenService,
    SqlAlchemyDocumentDerivativeRepository,
    SqlAlchemyDocumentGeneralImportRepository,
    SqlAlchemyDocumentGeneralRepository,
    SqlAlchemyDocumentRecordRepository,
    SqlAlchemyDocumentRepository,
    SqlAlchemyPermissionRepository,
    SqlAlchemyRefreshTokenRepository,
    SqlAlchemyRoleRepository,
    SqlAlchemyUserRepository,
)
from app.infrastructure.repositories.customer_repository import SqlAlchemyCustomerRepository
from app.infrastructure.repositories.fiscal_period_repository import (
    SqlAlchemyFiscalPeriodRepository,
)
from app.infrastructure.repositories.fiscal_repository import SqlAlchemyFiscalRepository
from app.infrastructure.repositories.inventory_repository import SqlAlchemyInventoryRepository
from app.infrastructure.repositories.price_list_repository import SqlAlchemyPriceListRepository
from app.infrastructure.repositories.privacy_repository import SqlAlchemyPrivacyRepository
from app.infrastructure.repositories.product_fiscal_repository import (
    SqlAlchemyProductFiscalRepository,
)
from app.infrastructure.repositories.purchase_consolidation_repository import (
    SqlAlchemyPurchaseConsolidationRepository,
)
from app.infrastructure.repositories.purchase_inventory_gateway import (
    SqlAlchemyPurchaseInventoryGateway,
)
from app.infrastructure.repositories.purchase_order_expense_document_repository import (
    SqlAlchemyPurchaseOrderExpenseDocumentRepository,
)
from app.infrastructure.repositories.purchase_order_repository import (
    SqlAlchemyPurchaseOrderRepository,
)
from app.infrastructure.repositories.purchase_quotation_document_repository import (
    SqlAlchemyPurchaseQuotationDocumentRepository,
)
from app.infrastructure.repositories.purchase_quotation_repository import (
    SqlAlchemyPurchaseQuotationRepository,
)
from app.infrastructure.repositories.purchase_repository import SqlAlchemyPurchaseRepository
from app.infrastructure.repositories.purchase_request_repository import (
    SqlAlchemyPurchaseRequestRepository,
)
from app.infrastructure.repositories.retaceo_repository import SqlAlchemyRetaceoRepository
from app.infrastructure.repositories.sales_discount_repository import (
    SqlAlchemySalesDiscountRepository,
)
from app.infrastructure.repositories.sales_order_repository import (
    SqlAlchemySalesOrderRepository,
)
from app.infrastructure.repositories.sales_quotation_repository import (
    SqlAlchemySalesQuotationRepository,
)

# Type aliases used widely in routers.
SessionDep = Annotated[AsyncSession, Depends(get_async_session)]

_bearer = HTTPBearer(auto_error=False)


# -------- repository / service factories --------
def get_user_repository(session: SessionDep) -> UserRepository:
    return SqlAlchemyUserRepository(session)


def get_refresh_token_repository(session: SessionDep) -> RefreshTokenRepository:
    return SqlAlchemyRefreshTokenRepository(session)


def get_role_repository(session: SessionDep) -> RoleRepository:
    return SqlAlchemyRoleRepository(session)


def get_permission_repository(session: SessionDep) -> PermissionRepository:
    return SqlAlchemyPermissionRepository(session)


def get_purchase_order_repository(session: SessionDep) -> PurchaseOrderRepository:
    return SqlAlchemyPurchaseOrderRepository(session)


def get_fiscal_settings_use_cases(session: SessionDep) -> FiscalSettingsUseCases:
    return FiscalSettingsUseCases(SqlAlchemyFiscalRepository(session))


def get_company_email_settings_use_cases(
    session: SessionDep,
) -> CompanyEmailSettingsUseCases:
    from app.infrastructure.dte_email import company_email_sender
    from app.infrastructure.repositories.company_email_repository import (
        SqlAlchemyCompanyEmailRepository,
    )

    return CompanyEmailSettingsUseCases(
        SqlAlchemyCompanyEmailRepository(session), company_email_sender
    )


def get_hacienda_credentials_use_cases(session: SessionDep) -> HaciendaCredentialsUseCases:
    from app.infrastructure.dte_worker import dte_client
    from app.infrastructure.repositories.hacienda_credentials_repository import (
        SqlAlchemyHaciendaCredentialsRepository,
    )

    return HaciendaCredentialsUseCases(
        SqlAlchemyHaciendaCredentialsRepository(session),
        SqlAlchemyFiscalRepository(session),
        dte_client(),
    )


def get_contingency_use_cases(session: SessionDep) -> ContingencyUseCases:
    from app.infrastructure.dte_worker import dte_client
    from app.infrastructure.repositories.contingency_responsible_repository import (
        SqlAlchemyContingencyResponsibleRepository,
    )
    from app.infrastructure.repositories.hacienda_credentials_repository import (
        SqlAlchemyHaciendaCredentialsRepository,
    )

    return ContingencyUseCases(
        SqlAlchemyFiscalRepository(session),
        SqlAlchemyContingencyResponsibleRepository(session),
        SqlAlchemyHaciendaCredentialsRepository(session),
        dte_client(),
    )


def get_fiscal_invalidation_use_cases(session: SessionDep) -> FiscalInvalidationUseCases:
    from app.infrastructure.dte_worker import dte_client
    from app.infrastructure.repositories.contingency_responsible_repository import (
        SqlAlchemyContingencyResponsibleRepository,
    )
    from app.infrastructure.repositories.sales_fiscal_invalidation_repository import (
        SqlAlchemySalesFiscalInvalidationRepository,
    )
    from app.infrastructure.repositories.sales_fiscal_repository import (
        SqlAlchemySalesFiscalRepository,
    )
    from app.infrastructure.repositories.sales_fiscal_return_repository import (
        SqlAlchemySalesFiscalReturnRepository,
    )

    return FiscalInvalidationUseCases(
        SqlAlchemySalesFiscalRepository(session),
        SqlAlchemySalesFiscalInvalidationRepository(session),
        get_sales_invoice_use_cases(session),
        SqlAlchemyContingencyResponsibleRepository(session),
        SqlAlchemySalesOrderRepository(session),
        dte_client(),
        get_transfer_remission_use_cases(session),
        SqlAlchemySalesFiscalReturnRepository(session),
        _periods(session),
    )


def get_sales_fiscal_return_use_cases(session: SessionDep) -> SalesFiscalReturnUseCases:
    from app.infrastructure.repositories.contingency_responsible_repository import (
        SqlAlchemyContingencyResponsibleRepository,
    )
    from app.infrastructure.repositories.sales_fiscal_invalidation_repository import (
        SqlAlchemySalesFiscalInvalidationRepository,
    )
    from app.infrastructure.repositories.sales_fiscal_repository import (
        SqlAlchemySalesFiscalRepository,
    )
    from app.infrastructure.repositories.sales_fiscal_return_repository import (
        SqlAlchemySalesFiscalReturnRepository,
    )

    return SalesFiscalReturnUseCases(
        SqlAlchemySalesFiscalRepository(session),
        SqlAlchemySalesFiscalReturnRepository(session),
        SqlAlchemySalesFiscalInvalidationRepository(session),
        SqlAlchemyContingencyResponsibleRepository(session),
        _periods(session),
    )


def get_sales_collection_use_cases(session: SessionDep) -> SalesCollectionUseCases:
    from app.infrastructure.repositories.sales_receivable_repository import (
        SqlAlchemySalesReceivableRepository,
    )

    return SalesCollectionUseCases(SqlAlchemySalesReceivableRepository(session), _credit(session))


def get_sales_receivable_use_cases(session: SessionDep) -> SalesReceivableUseCases:
    from app.infrastructure.repositories.sales_receivable_repository import (
        SqlAlchemySalesReceivableRepository,
    )

    return SalesReceivableUseCases(SqlAlchemySalesReceivableRepository(session), _periods(session))


def get_pos_use_cases(session: SessionDep) -> PosUseCases:
    from app.core.security import hash_password, verify_password
    from app.infrastructure.db import session as db_session
    from app.infrastructure.repositories.pos_repository import (
        SqlAlchemyPinAttempts,
        SqlAlchemyPosRepository,
    )

    # La fábrica se lee al llamar: las pruebas la reemplazan por la de su base.
    return PosUseCases(
        SqlAlchemyPosRepository(session),
        SqlAlchemyPinAttempts(db_session.async_session_factory, verify_password),
        hash_pin=hash_password,
        verify_password=verify_password,
    )


def get_fiscal_book_use_cases(session: SessionDep) -> FiscalBookUseCases:
    from app.infrastructure.repositories.fiscal_book_repository import (
        SqlAlchemyFiscalBookRepository,
    )

    return FiscalBookUseCases(SqlAlchemyFiscalBookRepository(session), _periods(session))


def get_fleet_fiscal_use_cases(session: SessionDep) -> FleetFiscalUseCases:
    from app.infrastructure.repositories.fleet_fiscal_repository import (
        SqlAlchemyFleetFiscalRepository,
    )

    return FleetFiscalUseCases(SqlAlchemyFleetFiscalRepository(session), _periods(session))


def _periods(session: AsyncSession) -> SqlAlchemyFiscalPeriodRepository:
    from app.infrastructure.repositories.fiscal_period_repository import (
        SqlAlchemyFiscalPeriodRepository,
    )

    return SqlAlchemyFiscalPeriodRepository(session)


def get_sales_analytics_use_cases(session: SessionDep) -> SalesAnalyticsUseCases:
    from app.infrastructure.repositories.sales_analytics_repository import (
        SqlAlchemySalesAnalyticsRepository,
    )

    return SalesAnalyticsUseCases(SqlAlchemySalesAnalyticsRepository(session))


def get_fiscal_period_use_cases(session: SessionDep) -> FiscalPeriodUseCases:
    from app.application.fiscal_periods import FiscalPeriodUseCases

    return FiscalPeriodUseCases(_periods(session), get_fiscal_book_use_cases(session))


def get_transfer_remission_use_cases(session: SessionDep) -> TransferRemissionUseCases:
    from app.infrastructure.repositories.price_list_repository import (
        SqlAlchemyPriceListRepository,
    )
    from app.infrastructure.repositories.product_fiscal_repository import (
        SqlAlchemyProductFiscalRepository,
    )
    from app.infrastructure.repositories.sales_fiscal_repository import (
        SqlAlchemySalesFiscalRepository,
    )
    from app.infrastructure.transfer_remission_source import SqlAlchemyDispatchedTransferSource

    return TransferRemissionUseCases(
        SqlAlchemySalesFiscalRepository(session),
        get_sales_invoice_use_cases(session),
        SqlAlchemyFiscalRepository(session),
        SqlAlchemyProductFiscalRepository(session),
        SqlAlchemyPriceListRepository(session),
        SqlAlchemyDispatchedTransferSource(session),
    )


def get_sales_fiscal_note_use_cases(session: SessionDep) -> SalesFiscalNoteUseCases:
    from app.infrastructure.repositories.sales_fiscal_invalidation_repository import (
        SqlAlchemySalesFiscalInvalidationRepository,
    )
    from app.infrastructure.repositories.sales_fiscal_repository import (
        SqlAlchemySalesFiscalRepository,
    )

    return SalesFiscalNoteUseCases(
        SqlAlchemySalesFiscalRepository(session),
        SqlAlchemySalesFiscalInvalidationRepository(session),
        get_sales_invoice_use_cases(session),
    )


def get_customer_use_cases(session: SessionDep) -> CustomerUseCases:
    return CustomerUseCases(SqlAlchemyCustomerRepository(session))


def get_product_fiscal_use_cases(session: SessionDep) -> ProductFiscalUseCases:
    return ProductFiscalUseCases(SqlAlchemyProductFiscalRepository(session))


def get_privacy_use_cases(session: SessionDep) -> PrivacyUseCases:
    return PrivacyUseCases(SqlAlchemyPrivacyRepository(session))


def get_price_list_use_cases(session: SessionDep) -> PriceListUseCases:
    return PriceListUseCases(SqlAlchemyPriceListRepository(session))


def get_sales_discount_use_cases(session: SessionDep) -> SalesDiscountUseCases:
    return SalesDiscountUseCases(
        SqlAlchemySalesDiscountRepository(session), SqlAlchemyPriceListRepository(session)
    )


def get_sales_quotation_use_cases(session: SessionDep) -> SalesQuotationUseCases:
    prices = SqlAlchemyPriceListRepository(session)
    fiscal = SqlAlchemyFiscalRepository(session)
    customers = SqlAlchemyCustomerRepository(session)
    repository = SqlAlchemySalesQuotationRepository(session)
    return SalesQuotationUseCases(
        repository, _sales_pricing(session, repository), prices, fiscal, customers
    )


def get_sales_order_use_cases(session: SessionDep) -> SalesOrderUseCases:
    repository = SqlAlchemySalesOrderRepository(session)
    return SalesOrderUseCases(
        repository,
        SqlAlchemySalesQuotationRepository(session),
        _sales_pricing(session, repository),
        SqlAlchemyPriceListRepository(session),
        SqlAlchemyCustomerRepository(session),
        _credit(session),
    )


def _credit(session: AsyncSession) -> SalesCreditRepository:
    from app.infrastructure.repositories.sales_credit_repository import (
        SqlAlchemySalesCreditRepository,
    )

    return SqlAlchemySalesCreditRepository(session)


def get_sales_invoice_email_use_cases(session: SessionDep) -> SalesInvoiceEmailUseCases:
    from app.infrastructure.repositories.company_email_repository import (
        SqlAlchemyCompanyEmailRepository,
    )
    from app.infrastructure.repositories.sales_fiscal_email_repository import (
        SqlAlchemySalesFiscalEmailRepository,
    )
    from app.infrastructure.repositories.sales_fiscal_repository import (
        SqlAlchemySalesFiscalRepository,
    )

    companies = SqlAlchemyCompanyEmailRepository(session)

    async def available(company_id: uuid.UUID) -> bool:
        if settings.SMTP_HOST:
            return True
        stored = await companies.get(company_id)
        return stored is not None and stored.settings.is_enabled

    return SalesInvoiceEmailUseCases(
        SqlAlchemySalesFiscalRepository(session),
        SqlAlchemySalesFiscalEmailRepository(session),
        available,
    )


def get_sales_invoice_use_cases(session: SessionDep) -> SalesInvoiceUseCases:
    from app.infrastructure.repositories.sales_fiscal_repository import (
        SqlAlchemySalesFiscalRepository,
    )

    return SalesInvoiceUseCases(
        SqlAlchemySalesFiscalRepository(session),
        SqlAlchemySalesOrderRepository(session),
        SqlAlchemyCustomerRepository(session),
        SqlAlchemyFiscalRepository(session),
        _credit(session),
    )


def _sales_pricing(session: AsyncSession, catalog: SalesCatalog) -> SalesDocumentPricing:
    return SalesDocumentPricing(
        catalog,
        SalesDiscountUseCases(
            SqlAlchemySalesDiscountRepository(session), SqlAlchemyPriceListRepository(session)
        ),
        SqlAlchemyFiscalRepository(session),
        SqlAlchemyCustomerRepository(session),
        SqlAlchemyProductFiscalRepository(session),
    )


def get_sales_tax_use_cases(session: SessionDep) -> SalesTaxUseCases:
    return SalesTaxUseCases(
        SqlAlchemyFiscalRepository(session),
        SqlAlchemyCustomerRepository(session),
        SqlAlchemyProductFiscalRepository(session),
    )


def get_purchase_repository(session: SessionDep) -> PurchaseRepository:
    return SqlAlchemyPurchaseRepository(session)


def get_retaceo_repository(session: SessionDep) -> RetaceoRepository:
    return SqlAlchemyRetaceoRepository(session)


def get_purchase_order_expense_document_repository(
    session: SessionDep,
) -> PurchaseOrderExpenseDocumentRepository:
    return SqlAlchemyPurchaseOrderExpenseDocumentRepository(session)


def get_purchase_quotation_repository(session: SessionDep) -> PurchaseQuotationRepository:
    return SqlAlchemyPurchaseQuotationRepository(session)


def get_purchase_request_repository(session: SessionDep) -> PurchaseRequestRepository:
    return SqlAlchemyPurchaseRequestRepository(session)


def get_purchase_consolidation_repository(session: SessionDep) -> PurchaseConsolidationRepository:
    return SqlAlchemyPurchaseConsolidationRepository(session)


def get_inventory_repository(session: SessionDep) -> InventoryRepository:
    return SqlAlchemyInventoryRepository(session)


def get_inventory_use_cases(
    repository: Annotated[InventoryRepository, Depends(get_inventory_repository)],
) -> InventoryUseCases:
    return InventoryUseCases(repository)


def get_inventory_kardex_read_use_cases(session: SessionDep) -> InventoryKardexReadUseCases:
    from app.application.inventory.kardex_read import InventoryKardexReadUseCases
    from app.infrastructure.repositories.inventory_kardex_read_repository import (
        SqlAlchemyInventoryKardexReadRepository,
    )

    return InventoryKardexReadUseCases(SqlAlchemyInventoryKardexReadRepository(session))


def get_audit_repository(session: SessionDep) -> AuditRepository:
    from app.infrastructure.repositories import SqlAlchemyAuditRepository

    return SqlAlchemyAuditRepository(session)


def get_audit_service(
    audit_repo: Annotated[AuditRepository, Depends(get_audit_repository)],
) -> AuditService:
    return AuditService(audit_repo)


def get_document_repository(session: SessionDep) -> DocumentRepository:
    return SqlAlchemyDocumentRepository(session)


def get_document_derivative_repository(session: SessionDep) -> DocumentDerivativeRepository:
    return SqlAlchemyDocumentDerivativeRepository(session)


def get_document_record_repository(session: SessionDep) -> DocumentRecordRepository:
    return SqlAlchemyDocumentRecordRepository(session)


def get_employee_repository(session: SessionDep) -> EmployeeRepository:
    from app.infrastructure.repositories import SqlAlchemyEmployeeRepository

    return SqlAlchemyEmployeeRepository(session)


def get_object_storage() -> ObjectStorage:
    return S3ObjectStorage(settings)


def get_malware_scanner() -> MalwareScanner:
    return ClamAVScanner(
        settings.CLAMAV_HOST, settings.CLAMAV_PORT, settings.CLAMAV_TIMEOUT_SECONDS
    )


def get_document_service(
    repository: Annotated[DocumentRepository, Depends(get_document_repository)],
    storage: Annotated[ObjectStorage, Depends(get_object_storage)],
    scanner: Annotated[MalwareScanner, Depends(get_malware_scanner)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
    derivatives: Annotated[
        DocumentDerivativeRepository, Depends(get_document_derivative_repository)
    ],
) -> DocumentService:
    return DocumentService(repository, storage, scanner, audit, settings, derivatives)


def get_purchase_order_expense_document_service(
    repository: Annotated[
        PurchaseOrderExpenseDocumentRepository,
        Depends(get_purchase_order_expense_document_repository),
    ],
    documents: Annotated[DocumentService, Depends(get_document_service)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
) -> PurchaseOrderExpenseDocumentService:
    return PurchaseOrderExpenseDocumentService(repository, documents, audit)


def get_purchase_quotation_document_repository(
    session: SessionDep,
) -> PurchaseQuotationDocumentRepository:
    return SqlAlchemyPurchaseQuotationDocumentRepository(session)


def get_purchase_quotation_document_service(
    repository: Annotated[
        PurchaseQuotationDocumentRepository,
        Depends(get_purchase_quotation_document_repository),
    ],
    documents: Annotated[DocumentService, Depends(get_document_service)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
) -> PurchaseQuotationDocumentService:
    return PurchaseQuotationDocumentService(repository, documents, audit)


def get_retaceo_cost_document_service(
    repository: Annotated[RetaceoRepository, Depends(get_retaceo_repository)],
    documents: Annotated[DocumentService, Depends(get_document_service)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
) -> RetaceoCostDocumentService:
    return RetaceoCostDocumentService(repository, documents, audit)


def get_document_record_service(
    documents: Annotated[DocumentService, Depends(get_document_service)],
    records: Annotated[DocumentRecordRepository, Depends(get_document_record_repository)],
    employees: Annotated[EmployeeRepository, Depends(get_employee_repository)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
) -> DocumentRecordService:
    return DocumentRecordService(documents, records, employees, audit)


def get_document_general_repository(session: SessionDep) -> DocumentGeneralRepository:
    return SqlAlchemyDocumentGeneralRepository(session)


def get_document_general_service(
    repository: Annotated[DocumentGeneralRepository, Depends(get_document_general_repository)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
) -> DocumentGeneralService:
    return DocumentGeneralService(repository, audit, max_depth=settings.DOCUMENT_GENERAL_MAX_DEPTH)


def get_document_general_import_repository(session: SessionDep) -> DocumentGeneralImportRepository:
    return SqlAlchemyDocumentGeneralImportRepository(session)


def get_document_general_import_service(
    imports: Annotated[
        DocumentGeneralImportRepository, Depends(get_document_general_import_repository)
    ],
    entries: Annotated[DocumentGeneralRepository, Depends(get_document_general_repository)],
    general: Annotated[DocumentGeneralService, Depends(get_document_general_service)],
    records: Annotated[DocumentRecordService, Depends(get_document_record_service)],
    audit: Annotated[AuditService, Depends(get_audit_service)],
) -> DocumentGeneralImportService:
    return DocumentGeneralImportService(imports, entries, general, records, audit, settings)


def get_token_service() -> TokenService:
    return JwtTokenService()


def get_password_policy() -> PasswordPolicy:
    return PasswordPolicy()


# -------- use case providers --------
def get_purchase_order_use_cases(
    repository: Annotated[PurchaseOrderRepository, Depends(get_purchase_order_repository)],
) -> PurchaseOrderUseCases:
    return PurchaseOrderUseCases(repository)


def get_purchase_use_cases(
    repository: Annotated[PurchaseRepository, Depends(get_purchase_repository)],
    orders: Annotated[PurchaseOrderRepository, Depends(get_purchase_order_repository)],
    session: SessionDep,
) -> PurchaseUseCases:
    inventory: PurchaseInventoryGateway = SqlAlchemyPurchaseInventoryGateway(session)
    return PurchaseUseCases(repository, orders, inventory)


def get_retaceo_use_cases(
    session: SessionDep,
    repository: Annotated[RetaceoRepository, Depends(get_retaceo_repository)],
    purchases: Annotated[PurchaseRepository, Depends(get_purchase_repository)],
    orders: Annotated[PurchaseOrderRepository, Depends(get_purchase_order_repository)],
    expense_documents: Annotated[
        PurchaseOrderExpenseDocumentRepository,
        Depends(get_purchase_order_expense_document_repository),
    ],
) -> RetaceoUseCases:
    from app.infrastructure.repositories.inventory_valuation_repository import (
        SqlAlchemyInventoryValuationRepository,
    )

    return RetaceoUseCases(
        repository,
        purchases,
        orders,
        expense_documents,
        SqlAlchemyInventoryValuationRepository(session),
    )


def get_purchase_quotation_use_cases(
    repository: Annotated[PurchaseQuotationRepository, Depends(get_purchase_quotation_repository)],
) -> PurchaseQuotationUseCases:
    return PurchaseQuotationUseCases(repository)


def get_purchase_request_use_cases(
    repository: Annotated[PurchaseRequestRepository, Depends(get_purchase_request_repository)],
) -> PurchaseRequestUseCases:
    return PurchaseRequestUseCases(repository)


def get_purchase_consolidation_use_cases(
    repository: Annotated[
        PurchaseConsolidationRepository, Depends(get_purchase_consolidation_repository)
    ],
    request_repository: Annotated[
        PurchaseRequestRepository, Depends(get_purchase_request_repository)
    ],
    quotation_repository: Annotated[
        PurchaseQuotationRepository, Depends(get_purchase_quotation_repository)
    ],
) -> PurchaseConsolidationUseCases:
    return PurchaseConsolidationUseCases(repository, request_repository, quotation_repository)


def get_purchase_consolidation_adjudication_use_cases(
    consolidation_repository: Annotated[
        PurchaseConsolidationRepository, Depends(get_purchase_consolidation_repository)
    ],
    quotation_repository: Annotated[
        PurchaseQuotationRepository, Depends(get_purchase_quotation_repository)
    ],
    purchase_order_repository: Annotated[
        PurchaseOrderRepository, Depends(get_purchase_order_repository)
    ],
) -> PurchaseConsolidationAdjudicationUseCases:
    return PurchaseConsolidationAdjudicationUseCases(
        consolidation_repository, quotation_repository, purchase_order_repository
    )


def get_sales_service(
    session: SessionDep, audit: Annotated[AuditService, Depends(get_audit_service)]
) -> SalesService:
    from app.application.sales.service import SalesService

    return SalesService(session, audit)


def get_sales_delivery_service(
    session: SessionDep,
    audit: Annotated[AuditService, Depends(get_audit_service)],
    inventory: Annotated[InventoryUseCases, Depends(get_inventory_use_cases)],
) -> SalesDeliveryService:
    from app.application.sales.deliveries import SalesDeliveryService

    return SalesDeliveryService(session, audit, inventory)


def get_sales_return_service(
    session: SessionDep,
    audit: Annotated[AuditService, Depends(get_audit_service)],
    inventory: Annotated[InventoryUseCases, Depends(get_inventory_use_cases)],
) -> SalesReturnService:
    from app.application.sales.returns import SalesReturnService

    return SalesReturnService(session, audit, inventory)


def get_return_fiscal_adjuster(
    session: SessionDep,
    audit: Annotated[AuditService, Depends(get_audit_service)],
) -> ReturnFiscalAdjuster:
    return ReturnFiscalAdjuster(
        session,
        get_sales_fiscal_note_use_cases(session),
        get_sales_fiscal_return_use_cases(session),
        audit,
    )


def get_authenticate_user_use_case(
    users: Annotated[UserRepository, Depends(get_user_repository)],
    sessions: Annotated[RefreshTokenRepository, Depends(get_refresh_token_repository)],
    tokens: Annotated[TokenService, Depends(get_token_service)],
) -> AuthenticateUserUseCase:
    return AuthenticateUserUseCase(users, sessions, tokens)


def get_refresh_token_use_case(
    users: Annotated[UserRepository, Depends(get_user_repository)],
    sessions: Annotated[RefreshTokenRepository, Depends(get_refresh_token_repository)],
    tokens: Annotated[TokenService, Depends(get_token_service)],
) -> RefreshTokenUseCase:
    return RefreshTokenUseCase(users, sessions, tokens)


def get_logout_use_case(
    sessions: Annotated[RefreshTokenRepository, Depends(get_refresh_token_repository)],
    tokens: Annotated[TokenService, Depends(get_token_service)],
) -> LogoutUseCase:
    return LogoutUseCase(sessions, tokens)


def get_register_user_use_case(
    users: Annotated[UserRepository, Depends(get_user_repository)],
    policy: Annotated[PasswordPolicy, Depends(get_password_policy)],
) -> RegisterUserUseCase:
    return RegisterUserUseCase(users, policy)


def get_current_user_use_case(
    users: Annotated[UserRepository, Depends(get_user_repository)],
) -> GetCurrentUserUseCase:
    return GetCurrentUserUseCase(users)


def get_check_permission_use_case(
    users: Annotated[UserRepository, Depends(get_user_repository)],
    roles: Annotated[RoleRepository, Depends(get_role_repository)],
) -> CheckPermissionUseCase:
    return CheckPermissionUseCase(users, roles)


# -------- authenticated user dependency --------
async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    tokens: Annotated[TokenService, Depends(get_token_service)],
    users: Annotated[UserRepository, Depends(get_user_repository)],
) -> User:
    """Resolve the Bearer token to a User. Raises 401 if missing/invalid."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("No autenticado.", code="not_authenticated")
    payload = tokens.verify_access_token(credentials.credentials)
    use_case = GetCurrentUserUseCase(users)
    result = await use_case.execute(payload.sub)
    # Stash the resolved user on the request state for downstream deps.
    request.state.user = result.user
    return result.user


CurrentUser = Annotated[User, Depends(get_current_user)]


# -------- require_permission dependency --------
def require_permission(required_code: str) -> Callable[..., Awaitable[User]]:
    """FastAPI dependency factory. Usage:

        @router.post("/users", dependencies=[Depends(require_permission("users:create"))])

    Superusers always pass. Non-superusers get their effective permissions
    computed from the DB. Raises 403 (AuthorizationError) if not granted.
    """

    async def _checker(
        request: Request,
        session: SessionDep,
        current: CurrentUser,
        checker: Annotated[CheckPermissionUseCase, Depends(get_check_permission_use_case)],
    ) -> User:
        raw_company = request.headers.get("X-Company-ID")
        try:
            if raw_company:
                company_id = uuid.UUID(raw_company)
            else:
                from app.infrastructure.models.organization import UserCompany

                membership = await session.scalar(
                    select(UserCompany)
                    .where(UserCompany.user_id == current.id)
                    .order_by(UserCompany.is_default.desc(), UserCompany.company_id)
                    .limit(1)
                )
                if membership is None:
                    raise AuthorizationError(
                        "Seleccione una empresa para continuar.", code="company_context_required"
                    )
                company_id = membership.company_id
        except ValueError as exc:
            raise AuthorizationError(
                "El contexto de empresa no es válido.", code="invalid_company_context"
            ) from exc
        result = await checker.execute(current.id, company_id, required_code)
        if not result.allowed:
            from app.core.logging import get_logger

            get_logger(__name__).warning(
                "access_denied",
                user_id=str(current.id),
                required_permission=required_code,
                reason=result.reason,
            )
            raise AuthorizationError(f"Permiso requerido: {required_code}", code="forbidden")
        # Permission assignment alone is not proof of a current company
        # membership (stale/corrupt role rows must fail closed).  Validate the
        # company and membership before persisting the effective tenant so
        # resource routers can bind globally addressed rows to the same tenant.
        from app.api.v1.company_access import authorize_request_company

        await authorize_request_company(request, session, current, company_id)
        return current

    return _checker


def require_any_permission(*required_codes: str) -> Callable[..., Awaitable[User]]:
    """Authorize a request when at least one of the supplied permissions exists.

    This is used by the shared document library: an employee expediente is
    visible to the HR permission family while the central library uses the
    generic ``documents:*`` family.  The tenant context is still resolved and
    validated exactly once, just like :func:`require_permission`.
    """
    if not required_codes:
        raise ValueError("At least one permission is required")

    async def _checker(
        request: Request,
        session: SessionDep,
        current: CurrentUser,
        checker: Annotated[CheckPermissionUseCase, Depends(get_check_permission_use_case)],
    ) -> User:
        raw_company = request.headers.get("X-Company-ID")
        try:
            if raw_company:
                company_id = uuid.UUID(raw_company)
            else:
                from app.infrastructure.models.organization import UserCompany

                membership = await session.scalar(
                    select(UserCompany)
                    .where(UserCompany.user_id == current.id)
                    .order_by(UserCompany.is_default.desc(), UserCompany.company_id)
                    .limit(1)
                )
                if membership is None:
                    raise AuthorizationError(
                        "Seleccione una empresa para continuar.", code="company_context_required"
                    )
                company_id = membership.company_id
        except ValueError as exc:
            raise AuthorizationError(
                "El contexto de empresa no es válido.", code="invalid_company_context"
            ) from exc
        allowed = False
        granted_codes: list[str] = []
        for code in required_codes:
            result = await checker.execute(current.id, company_id, code)
            if result.allowed:
                allowed = True
                granted_codes.append(code)
        if not allowed:
            raise AuthorizationError(
                f"Se requiere uno de estos permisos: {', '.join(required_codes)}", code="forbidden"
            )
        from app.api.v1.company_access import authorize_request_company

        await authorize_request_company(request, session, current, company_id)
        # Routers that serve more than one document module use this small
        # request-local capability set to filter modules before pagination.
        request.state.granted_permission_codes = tuple(granted_codes)
        return current

    return _checker


__all__ = [
    "CurrentUser",
    "SessionDep",
    "get_authenticate_user_use_case",
    "get_check_permission_use_case",
    "get_current_user",
    "get_current_user_use_case",
    "get_document_general_repository",
    "get_document_general_service",
    "get_document_record_repository",
    "get_document_record_service",
    "get_document_service",
    "get_employee_repository",
    "get_logout_use_case",
    "get_password_policy",
    "get_permission_repository",
    "get_purchase_consolidation_repository",
    "get_purchase_consolidation_use_cases",
    "get_purchase_order_expense_document_repository",
    "get_purchase_order_expense_document_service",
    "get_purchase_order_repository",
    "get_purchase_order_use_cases",
    "get_purchase_quotation_repository",
    "get_purchase_quotation_use_cases",
    "get_purchase_repository",
    "get_purchase_request_repository",
    "get_purchase_request_use_cases",
    "get_purchase_use_cases",
    "get_refresh_token_repository",
    "get_refresh_token_use_case",
    "get_register_user_use_case",
    "get_retaceo_cost_document_service",
    "get_retaceo_repository",
    "get_retaceo_use_cases",
    "get_role_repository",
    "get_token_service",
    "get_user_repository",
    "require_any_permission",
    "require_permission",
]
