from decimal import Decimal
import re
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class InputModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class LoginBody(BaseModel):
    username: str
    password: str


class CustomerBody(InputModel):
    full_name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=9, max_length=16)

    @field_validator("phone")
    @classmethod
    def phone_format(cls, v):
        if not re.fullmatch(r"\+[1-9][0-9]{7,14}", v.strip()):
            raise ValueError(
                "Телефон должен быть в международном формате, например +79991234567"
            )
        return v.strip()


class OrderItem(InputModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=1000)


class OrderBody(InputModel):
    customer_id: Optional[int] = Field(default=None, gt=0)
    customer: Optional[CustomerBody] = None
    items: list[OrderItem] = Field(min_length=1)
    address: Optional[str] = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def check_customer(self):
        if (self.customer_id is None) == (self.customer is None):
            raise ValueError("Укажите либо customer, либо customer_id")
        return self


class ProductBody(InputModel):
    category_id: int = Field(gt=0)
    sku: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=250)
    price: Decimal = Field(gt=0, le=1000000000, decimal_places=2)
    active: bool = True
    reorder_point: int = Field(default=5, ge=0)


class ProductPatch(InputModel):
    category_id: int | None = Field(None, gt=0)
    name: str | None = Field(None, min_length=1, max_length=250)
    price: Decimal | None = Field(None, gt=0, le=1000000000, decimal_places=2)
    active: bool | None = None
    reorder_point: int | None = Field(None, ge=0)

    @model_validator(mode="after")
    def check_fields(self):
        if not self.model_fields_set or any(
            getattr(self, key) is None for key in self.model_fields_set
        ):
            raise ValueError("Передайте хотя бы одно поле без null")
        return self


class SupplyBody(InputModel):
    supplier_id: int = Field(gt=0)
    product_id: int = Field(gt=0)
    document_no: str = Field(min_length=1, max_length=100)
    quantity: int = Field(gt=0)
    unit_cost: Decimal = Field(gt=0, le=1000000000, decimal_places=2)


class SupplierBody(InputModel):
    name: str = Field(min_length=1, max_length=250)
    tax_id: str = Field(pattern=r"^[0-9]{10}([0-9]{2})?$")


class CustomerPatch(InputModel):
    full_name: str | None = Field(None, min_length=1, max_length=120)
    phone: str | None = Field(None, pattern=r"^\+[1-9][0-9]{7,14}$")

    @model_validator(mode="after")
    def check_fields(self):
        if not self.model_fields_set or any(
            getattr(self, k) is None for k in self.model_fields_set
        ):
            raise ValueError("Укажите имя или телефон без null")
        return self


class CategoryBody(InputModel):
    name: str = Field(min_length=1, max_length=120)


class SupplierPatch(InputModel):
    name: str | None = Field(None, min_length=1, max_length=250)
    tax_id: str | None = Field(None, pattern=r"^[0-9]{10}([0-9]{2})?$")

    @model_validator(mode="after")
    def check_fields(self):
        if not self.model_fields_set or any(
            getattr(self, key) is None for key in self.model_fields_set
        ):
            raise ValueError("Укажите название или ИНН без null")
        return self
