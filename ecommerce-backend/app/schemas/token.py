from pydantic import BaseModel


class Token(BaseModel):
    """
    Response returned by POST /login.
    Referred to as the user's "Access Key" — paste the `access_token`
    value directly into Swagger's single Authorize field.
    """

    access_token: str
    token_type: str = "bearer"
