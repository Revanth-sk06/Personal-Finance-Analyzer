"""
app/agents/budget_advisor/tools.py — Analytical tools for the Budget Advisor Agent.
"""

import uuid
from datetime import date, timedelta
from typing import Dict, Any, List

import structlog
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.budget import Budget
from app.db.models.category import Category
from app.db.models.transaction import Transaction

logger = structlog.get_logger(__name__)


class BudgetAdvisorTools:
    def __init__(self, db: AsyncSession, user_id: uuid.UUID):
        self.db = db
        self.user_id = user_id

    async def calculate_overspending(self, start_date: str, end_date: str) -> Dict[str, Any]:
        """
        Calculates overspending per category for the given date range.
        Prorates monthly budgets based on the number of days in the range.
        
        Args:
            start_date: ISO format date string (YYYY-MM-DD)
            end_date: ISO format date string (YYYY-MM-DD)
            
        Returns:
            Dictionary containing category slugs, spent amount, budget limit, and overspend percentage.
        """
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
        days_in_range = (end - start).days + 1
        
        # We assume standard 30-day month for simple proration
        proration_factor = min(days_in_range / 30.0, 1.0)
        
        # 1. Fetch budgets for user
        budgets_query = select(Budget, Category).join(Category).where(
            and_(Budget.user_id == self.user_id, Budget.is_active == True)
        )
        budgets_result = await self.db.execute(budgets_query)
        
        budget_map = {}
        for b, c in budgets_result.all():
            budget_map[c.slug] = {
                "limit": float(b.monthly_limit),
                "prorated_limit": float(b.monthly_limit) * proration_factor
            }
            
        # 2. Fetch spending grouped by category
        spending_query = select(
            Category.slug,
            func.sum(Transaction.amount).label("total_spent")
        ).join(Category, Transaction.category_id == Category.id).where(
            and_(
                Transaction.user_id == self.user_id,
                Transaction.transaction_date >= start,
                Transaction.transaction_date <= end,
                Transaction.amount > 0  # Only count expenses (positive amount)
            )
        ).group_by(Category.slug)
        
        spending_result = await self.db.execute(spending_query)
        
        report = []
        total_budget = 0.0
        total_spent = 0.0
        total_overspending = 0.0
        
        for slug, spent in spending_result.all():
            spent_float = float(spent)
            total_spent += spent_float
            
            budget_info = budget_map.get(slug)
            if budget_info:
                prorated = budget_info["prorated_limit"]
                total_budget += prorated
                
                is_over = spent_float > prorated
                overspend_amt = max(0, spent_float - prorated)
                total_overspending += overspend_amt
                
                report.append({
                    "category": slug,
                    "spent": round(spent_float, 2),
                    "prorated_limit": round(prorated, 2),
                    "is_overspending": is_over,
                    "overspend_amount": round(overspend_amt, 2),
                    "percentage_of_budget": round((spent_float / prorated) * 100, 1) if prorated > 0 else 0
                })
            else:
                report.append({
                    "category": slug,
                    "spent": round(spent_float, 2),
                    "prorated_limit": 0.0,
                    "is_overspending": True,
                    "overspend_amount": round(spent_float, 2),
                    "percentage_of_budget": None # No budget defined
                })
                
        return {
            "period": f"{start_date} to {end_date}",
            "days_analyzed": days_in_range,
            "proration_factor": round(proration_factor, 2),
            "total_prorated_budget": round(total_budget, 2),
            "total_spent": round(total_spent, 2),
            "total_overspending": round(total_overspending, 2),
            "category_details": report
        }

    async def analyze_trends(self, start_date: str, end_date: str) -> Dict[str, Any]:
        """
        Calculates period-over-period (PoP) spending trends.
        Compares the given date range against the immediately preceding period of the same length.
        """
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
        days = (end - start).days + 1
        
        prev_end = start - timedelta(days=1)
        prev_start = prev_end - timedelta(days=days - 1)
        
        # Helper to get spending
        async def get_spending(s: date, e: date) -> Dict[str, float]:
            query = select(Category.slug, func.sum(Transaction.amount)).join(
                Category, Transaction.category_id == Category.id
            ).where(
                and_(
                    Transaction.user_id == self.user_id,
                    Transaction.transaction_date >= s,
                    Transaction.transaction_date <= e,
                    Transaction.amount > 0
                )
            ).group_by(Category.slug)
            
            res = await self.db.execute(query)
            return {slug: float(amt) for slug, amt in res.all()}
            
        current_spending = await get_spending(start, end)
        prev_spending = await get_spending(prev_start, prev_end)
        
        all_categories = set(current_spending.keys()).union(set(prev_spending.keys()))
        
        trends = []
        total_curr = sum(current_spending.values())
        total_prev = sum(prev_spending.values())
        
        for cat in all_categories:
            curr = current_spending.get(cat, 0.0)
            prev = prev_spending.get(cat, 0.0)
            
            if prev > 0:
                growth_pct = ((curr - prev) / prev) * 100
            else:
                growth_pct = 100.0 if curr > 0 else 0.0
                
            trends.append({
                "category": cat,
                "current_spend": round(curr, 2),
                "previous_spend": round(prev, 2),
                "growth_percentage": round(growth_pct, 1),
                "trend_alert": growth_pct > 15.0 # Flag if > 15% growth
            })
            
        return {
            "current_period": f"{start.isoformat()} to {end.isoformat()}",
            "previous_period": f"{prev_start.isoformat()} to {prev_end.isoformat()}",
            "total_current_spend": round(total_curr, 2),
            "total_previous_spend": round(total_prev, 2),
            "overall_growth_percentage": round(((total_curr - total_prev) / total_prev) * 100, 1) if total_prev > 0 else 0,
            "category_trends": trends
        }

    async def get_financial_health_score(self, start_date: str, end_date: str) -> Dict[str, Any]:
        """
        Calculates the Financial Health Score based on Adherence, Savings Rate, Fixed/Variable Ratio, and Trends.
        """
        overspending_data = await self.calculate_overspending(start_date, end_date)
        trend_data = await self.analyze_trends(start_date, end_date)
        
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
        
        # Fetch Income (negative amount in our schema, or specific category)
        income_query = select(func.sum(Transaction.amount)).where(
            and_(
                Transaction.user_id == self.user_id,
                Transaction.transaction_date >= start,
                Transaction.transaction_date <= end,
                Transaction.amount < 0
            )
        )
        income_result = await self.db.execute(income_query)
        income_raw = income_result.scalar_one_or_none() or 0.0
        income = abs(float(income_raw))
        
        total_expenses = overspending_data["total_spent"]
        total_budget = overspending_data["total_prorated_budget"]
        total_overspend = overspending_data["total_overspending"]
        
        # 1. Budget Adherence (40 points)
        adherence_score = 0
        if total_budget > 0:
            adherence_ratio = max(0, (total_budget - total_overspend) / total_budget)
            adherence_score = adherence_ratio * 40
        else:
            adherence_score = 20 # Neutral if no budgets set
            
        # 2. Savings Rate (30 points)
        savings_score = 0
        if income > 0:
            savings_rate = (income - total_expenses) / income
            if savings_rate >= 0.20:
                savings_score = 30
            elif savings_rate > 0:
                savings_score = (savings_rate / 0.20) * 30
        
        # 3. Fixed vs Variable (20 points)
        # Assuming fixed expenses are categories like 'housing', 'bills-utilities', 'insurance'
        fixed_categories = ['housing', 'bills-utilities', 'insurance', 'debt-repayment']
        fixed_spend = sum([c["spent"] for c in overspending_data["category_details"] if c["category"] in fixed_categories])
        
        fixed_score = 20
        if income > 0:
            fixed_ratio = fixed_spend / income
            if fixed_ratio > 0.50:
                # Penalize down to 0 as it approaches 100%
                penalty = min(20, ((fixed_ratio - 0.50) / 0.50) * 20)
                fixed_score = 20 - penalty
                
        # 4. Trend Modifier (10 points)
        trend_score = 10 if trend_data["overall_growth_percentage"] < 0 else 0
        
        final_score = int(adherence_score + savings_score + fixed_score + trend_score)
        
        return {
            "health_score": min(100, max(0, final_score)),
            "components": {
                "budget_adherence_score": round(adherence_score, 1),
                "savings_rate_score": round(savings_score, 1),
                "fixed_ratio_score": round(fixed_score, 1),
                "trend_modifier_score": trend_score
            },
            "raw_metrics": {
                "total_income": round(income, 2),
                "total_expenses": round(total_expenses, 2),
                "fixed_expenses": round(fixed_spend, 2)
            }
        }
