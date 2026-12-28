from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import auth, models, ratelimit, schemas
from ..database import get_db

router = APIRouter(tags=["Accounts"])


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


# The second path is the first version's address, kept so older clients still work
@router.post("/auth/register", response_model=schemas.Customer, status_code=201)
@router.post("/signup", response_model=schemas.Customer, status_code=201, include_in_schema=False)
def register(data: schemas.SignupRequest, request: Request, db: Session = Depends(get_db)):
    ratelimit.enforce(f"signup:{client_ip(request)}", 20, 60, "Too many sign-ups.")

    if db.query(models.Customer).filter(func.lower(models.Customer.email) == data.email).first():
        raise HTTPException(400, "Email already exists")

    customer = models.Customer(
        customer_name=data.customer_name,
        email=data.email,
        city=data.city,
        age=data.age,
        password_hash=auth.hash_password(data.password),
        role="customer",
    )
    db.add(customer)
    try:
        db.commit()
    except IntegrityError:  # someone used the same email a moment ago
        db.rollback()
        raise HTTPException(400, "Email already exists")
    db.refresh(customer)
    return customer


@router.post("/auth/login", response_model=schemas.TokenOut)
@router.post("/login", response_model=schemas.TokenOut, include_in_schema=False)
def login(data: schemas.LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = data.email.lower()
    ratelimit.enforce(f"login:{client_ip(request)}:{email}", 5, 60, "Too many attempts.")

    customer = db.query(models.Customer).filter(
        func.lower(models.Customer.email) == email,
        models.Customer.password_hash.isnot(None),
    ).first()
    saved_hash = customer.password_hash if customer else auth.UNKNOWN_USER_HASH
    if not auth.verify_password(data.password, saved_hash) or customer is None:
        raise HTTPException(401, "Wrong email or password")
    return {"access_token": auth.create_token(customer)}


@router.post("/auth/logout", status_code=204)
def logout(db: Session = Depends(get_db), current: models.Customer = Depends(auth.get_current_customer)):
    """Ends every session of this customer, on all devices."""
    current.token_version = models.Customer.token_version + 1
    db.commit()


@router.get("/me", response_model=schemas.Me)
def me(current: models.Customer = Depends(auth.get_current_customer)):
    return current


@router.get("/customers", response_model=List[schemas.Customer])
def list_customers(db: Session = Depends(get_db), admin: models.Customer = Depends(auth.require_admin)):
    return db.query(models.Customer).order_by(models.Customer.customer_id).all()


# ---------- Saved addresses ----------
@router.get("/addresses", response_model=List[schemas.AddressOut])
def list_addresses(db: Session = Depends(get_db), current: models.Customer = Depends(auth.get_current_customer)):
    return (
        db.query(models.Address)
        .filter_by(customer_id=current.customer_id)
        .order_by(models.Address.address_id.desc())
        .all()
    )


@router.post("/addresses", response_model=schemas.AddressOut, status_code=201)
def add_address(
    data: schemas.AddressIn,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer),
):
    if db.query(models.Address).filter_by(customer_id=current.customer_id).count() >= 20:
        raise HTTPException(400, "You can save 20 addresses. Delete one first.")
    address = models.Address(customer_id=current.customer_id, **data.model_dump())
    db.add(address)
    db.commit()
    db.refresh(address)
    return address


@router.delete("/addresses/{address_id}", status_code=204)
def delete_address(
    address_id: schemas.Id,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer),
):
    """Old orders keep their own copy of the address."""
    deleted = db.query(models.Address).filter_by(
        address_id=address_id, customer_id=current.customer_id
    ).delete()
    if not deleted:
        raise HTTPException(404, "Address not found")
    db.commit()
