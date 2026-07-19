"""
models.py
---------
Typed data schemas for the pipeline, using pydantic. Using real model
classes (instead of plain dicts) means typos in field access are caught
immediately, every field is self-documenting, and model_dump() gives a
clean dict for building the final DataFrame.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class CompanyMeta(BaseModel):
    """Company identity/classification metadata from Yahoo Finance's .info."""

    ticker: str
    name: Optional[str] = None
    country: Optional[str] = None
    sector: Optional[str] = None
    industry: Optional[str] = None
    currency: Optional[str] = None


class CompanyFinancialRecord(BaseModel):
    """One row of the final dataset: one company, one fiscal year."""

    ticker: str = Field(..., description="Exchange ticker symbol")
    company_name: Optional[str] = Field(None, description="Company name")
    country: Optional[str] = Field(None, description="Headquarters country")
    industry: Optional[str] = Field(None, description="Industry classification")
    sector: Optional[str] = Field(None, description="Broader sector classification")

    year: int = Field(..., description="Fiscal year reported by the company")

    revenue: Optional[float] = Field(None, description="Total revenue")
    revenue_unit: Optional[str] = Field(None, description="Currency of the financials, e.g. USD")
    gross_profit: Optional[float] = Field(None, description="Gross profit")
    operating_income: Optional[float] = Field(None, description="Operating income")
    net_income: Optional[float] = Field(None, description="Net income")
    ebitda: Optional[float] = Field(None, description="EBITDA")
    total_assets: Optional[float] = Field(None, description="Total assets (balance sheet)")

    is_outlier_year: bool = Field(
        False, description="True if this year's financials look like a one-off extreme event"
    )
