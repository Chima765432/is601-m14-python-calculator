from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.factory import CalculationFactory
from app.models.calculation import Calculation
from app.models.user import User
from app.schemas.calculation import CalculationCreate, CalculationRead

router = APIRouter(prefix="/calculations", tags=["calculations"])


def compute(data: CalculationCreate) -> float:
    return CalculationFactory.create(data.type.value).compute(data.a, data.b)


def get_own_calculation(calc_id: int, user: User, db: Session) -> Calculation:
    calc = db.get(Calculation, calc_id)
    if calc is None or calc.user_id != user.id:
        raise HTTPException(status_code=404, detail="Calculation not found")
    return calc


@router.get("", response_model=list[CalculationRead])
def browse(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(Calculation)
        .filter_by(user_id=user.id)
        .order_by(Calculation.id)
        .all()
    )


@router.get("/{calc_id}", response_model=CalculationRead)
def read(
    calc_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_own_calculation(calc_id, user, db)


@router.put("/{calc_id}", response_model=CalculationRead)
def edit(
    calc_id: int,
    data: CalculationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    calc = get_own_calculation(calc_id, user, db)
    calc.a = data.a
    calc.b = data.b
    calc.type = data.type.value
    calc.result = compute(data)
    db.commit()
    db.refresh(calc)
    return calc


@router.post("", response_model=CalculationRead, status_code=201)
def add(
    data: CalculationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    calc = Calculation(
        a=data.a, b=data.b, type=data.type.value, result=compute(data), user_id=user.id
    )
    db.add(calc)
    db.commit()
    db.refresh(calc)
    return calc


@router.delete("/{calc_id}", status_code=204)
def delete(
    calc_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    calc = get_own_calculation(calc_id, user, db)
    db.delete(calc)
    db.commit()
    return Response(status_code=204)
