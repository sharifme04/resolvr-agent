"""The demo customers a visitor can act as."""

from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict

from resolvr.api.problem_details import ProblemDetails
from resolvr.api.session import CurrentSandbox
from resolvr.application.ports.customer_store import CustomerStore
from resolvr.domain.shop import Language
from resolvr.infrastructure.database.customer_store import PostgresCustomerStore

router = APIRouter(prefix="/customers", tags=["customers"])


class CustomerView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    language: Language


class CustomerList(BaseModel):
    items: list[CustomerView]


def customer_store(request: Request) -> CustomerStore:
    return PostgresCustomerStore(request.app.state.engine)


@router.get("", responses={HTTPStatus.UNAUTHORIZED: {"model": ProblemDetails}})
async def list_customers(
    sandbox: CurrentSandbox, store: Annotated[CustomerStore, Depends(customer_store)]
) -> CustomerList:
    customers = await store.list_customers(sandbox.id)
    return CustomerList(items=[CustomerView.model_validate(customer) for customer in customers])
