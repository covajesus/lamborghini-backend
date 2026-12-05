from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_location_repo
from app.domain.entities import CustomerAddress
from app.schemas.locations import (
    CommuneRead,
    CustomerAddressCreate,
    CustomerAddressDefaultBody,
    CustomerAddressRead,
    RegionRead,
    StreetSuggestionRead,
)

router = APIRouter(tags=["locations"])


def _address_read(repo, item: CustomerAddress) -> CustomerAddressRead:
    region = repo.get_region(item.region_id)
    commune = repo.get_commune(item.commune_id)
    payload = CustomerAddressRead.model_validate(item, from_attributes=True)
    return payload.model_copy(
        update={
            "region_name": region.name if region else "",
            "commune_name": commune.name if commune else "",
        }
    )


@router.get("/locations/regions", response_model=list[RegionRead])
def list_regions(repo=Depends(get_location_repo)) -> list[RegionRead]:
    """
    Public list of Chile regions.

    @return: Active regions
    """
    return [RegionRead.model_validate(item, from_attributes=True) for item in repo.list_regions()]


@router.get("/locations/communes", response_model=list[CommuneRead])
def list_communes(
    region_id: str = Query(..., min_length=1),
    repo=Depends(get_location_repo),
) -> list[CommuneRead]:
    """
    Communes for a region.

    @param region_id: Region id
    @return: Active communes
    """
    return [
        CommuneRead.model_validate(item, from_attributes=True)
        for item in repo.list_communes(region_id)
    ]


@router.get("/locations/streets", response_model=list[StreetSuggestionRead])
def search_streets(
    q: str = Query("", min_length=0),
    commune_id: str = Query(..., min_length=1),
    limit: int = Query(10, ge=1, le=20),
    repo=Depends(get_location_repo),
) -> list[StreetSuggestionRead]:
    """
    Street autocomplete suggestions for a commune.

    @param q: Search text
    @param commune_id: Commune id
    @param limit: Max rows
    @return: Matching street suggestions
    """
    return [
        StreetSuggestionRead.model_validate(item, from_attributes=True)
        for item in repo.search_streets(query=q, commune_id=commune_id, limit=limit)
    ]


@router.get("/storefront/addresses", response_model=list[CustomerAddressRead])
def list_addresses(
    email: str = Query(..., min_length=3),
    repo=Depends(get_location_repo),
) -> list[CustomerAddressRead]:
    """
    Saved addresses for a storefront session email.

    @param email: Customer email
    @return: Address rows with region/commune names
    """
    return [_address_read(repo, item) for item in repo.list_addresses(email)]


@router.post(
    "/storefront/addresses",
    response_model=CustomerAddressRead,
    status_code=status.HTTP_201_CREATED,
)
def create_address(payload: CustomerAddressCreate, repo=Depends(get_location_repo)) -> CustomerAddressRead:
    """
    Persist a shipping address for the customer email.

    @param payload: Address create DTO
    @return: Created address
    """
    region = repo.get_region(payload.region_id)
    commune = repo.get_commune(payload.commune_id)
    if not region or not region.active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid region")
    if not commune or not commune.active or commune.region_id != payload.region_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid commune")

    created = repo.create_address(
        CustomerAddress(
            id="",
            email=str(payload.email),
            recipient_name=payload.recipient_name.strip(),
            phone=payload.phone.strip(),
            street=payload.street.strip(),
            region_id=payload.region_id,
            commune_id=payload.commune_id,
            label=payload.label.strip(),
            is_default=payload.is_default,
        )
    )
    return _address_read(repo, created)


@router.patch("/storefront/addresses/{address_id}/default", response_model=CustomerAddressRead)
def set_default_address(
    address_id: str,
    payload: CustomerAddressDefaultBody,
    repo=Depends(get_location_repo),
) -> CustomerAddressRead:
    """
    Mark one address as default for the email.

    @param address_id: Address id
    @param payload: Email body
    @return: Updated address
    """
    try:
        updated = repo.set_default_address(address_id, str(payload.email))
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found") from exc
    return _address_read(repo, updated)
