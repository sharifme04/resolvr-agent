"""Hands the routes their stores, built on the app's one connection pool."""

from fastapi import Request

from resolvr.application.ports.approval_queue import ApprovalQueue
from resolvr.application.ports.conversation_reader import ConversationReader
from resolvr.application.ports.customer_store import CustomerStore
from resolvr.application.ports.sandbox_store import SandboxStore
from resolvr.application.ports.staff_reader import StaffReader
from resolvr.application.ports.unit_of_work import OpenUnitOfWork
from resolvr.infrastructure.database.approval_queue import PostgresApprovalQueue
from resolvr.infrastructure.database.conversation_reader import PostgresConversationReader
from resolvr.infrastructure.database.customer_store import PostgresCustomerStore
from resolvr.infrastructure.database.sandbox_store import PostgresSandboxStore
from resolvr.infrastructure.database.staff_reader import PostgresStaffReader
from resolvr.infrastructure.database.unit_of_work import unit_of_work_opener


def approval_queue(request: Request) -> ApprovalQueue:
    return PostgresApprovalQueue(request.app.state.engine)


def conversation_reader(request: Request) -> ConversationReader:
    return PostgresConversationReader(request.app.state.engine)


def customer_store(request: Request) -> CustomerStore:
    return PostgresCustomerStore(request.app.state.engine)


def sandbox_store(request: Request) -> SandboxStore:
    return PostgresSandboxStore(request.app.state.engine)


def staff_reader(request: Request) -> StaffReader:
    return PostgresStaffReader(request.app.state.engine)


def open_unit_of_work(request: Request) -> OpenUnitOfWork:
    return unit_of_work_opener(request.app.state.engine, request.app.state.live_updates)
