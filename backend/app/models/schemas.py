"""Pydantic v2 请求 DTO 与响应视图模型定义。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ListingStatus = Literal["ON_SHELF", "OFF_SHELF"]
ListingSort = Literal["new", "title"]


class ErrorResponse(BaseModel):
    code: str
    message: str
    detail: object | None = None


class RegisterRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    studentNo: str = Field(..., min_length=3, max_length=32, description="学号，全局唯一")
    name: str = Field(..., min_length=1, max_length=32, description="学生姓名或昵称")
    password: str = Field(..., min_length=8, max_length=72, description="登录口令，至少 8 位")

    @field_validator("studentNo")
    @classmethod
    def validate_student_no(cls, v: str) -> str:
        if not v:
            raise ValueError("学号不能为空")
        return v


class LoginRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    studentNo: str = Field(..., min_length=1, max_length=32)
    password: str = Field(..., min_length=1, max_length=72)


class StudentView(BaseModel):
    id: str
    studentNo: str
    name: str
    createdAt: str


class CategoryView(BaseModel):
    code: str
    name: str
    examples: str = ""
    enabled: bool = True
    sortOrder: int = 0


class ListingCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(..., min_length=2, max_length=60, description="物品名称")
    description: str = Field(default="", max_length=500, description="物品成色与补充说明")
    offerCategory: str = Field(..., min_length=1, max_length=24, description="提供品类编码")
    wantCategory: str = Field(..., min_length=1, max_length=24, description="期望品类编码")

    @model_validator(mode="after")
    def validate_distinct_categories(self) -> ListingCreateRequest:
        if self.offerCategory == self.wantCategory:
            raise ValueError("提供品类与期望品类不能相同")
        return self


class ListingUpdateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(..., min_length=2, max_length=60)
    description: str = Field(default="", max_length=500)
    offerCategory: str = Field(..., min_length=1, max_length=24)
    wantCategory: str = Field(..., min_length=1, max_length=24)

    @model_validator(mode="after")
    def validate_distinct_categories(self) -> ListingUpdateRequest:
        if self.offerCategory == self.wantCategory:
            raise ValueError("提供品类与期望品类不能相同")
        return self


class ListingStatusRequest(BaseModel):
    status: ListingStatus


class ListingView(BaseModel):
    id: str
    title: str
    description: str
    offerCategory: str
    offerCategoryName: str
    wantCategory: str
    wantCategoryName: str
    status: ListingStatus
    ownerId: str
    ownerName: str
    ownerStudentNo: str
    createdAt: str
    updatedAt: str
    outDegree: int = 0
    inDegree: int = 0


class PaginatedListingsResponse(BaseModel):
    items: list[ListingView]
    total: int
    page: int
    size: int


class MatchParticipant(BaseModel):
    listingId: str
    title: str
    offerCategory: str
    offerCategoryName: str
    wantCategory: str
    wantCategoryName: str
    ownerId: str
    ownerName: str
    ownerStudentNo: str
    isStart: bool = False


class TransferStep(BaseModel):
    step: int
    fromStudentId: str
    fromName: str
    toStudentId: str
    toName: str
    itemTitle: str
    offerCategory: str
    offerCategoryName: str
    fromListingId: str
    toListingId: str
    summary: str


class MatchCycleView(BaseModel):
    cycleKey: str
    size: int
    canonicalStartId: str
    participants: list[MatchParticipant]
    transfers: list[TransferStep]


class GapHintView(BaseModel):
    targetSize: int
    missingOfferCategory: str
    missingOfferCategoryName: str
    missingWantCategory: str
    missingWantCategoryName: str
    existingPartnerName: str | None = None
    existingPartnerItem: str | None = None
    existingPartnerListingId: str | None = None
    description: str


class QueryMetaView(BaseModel):
    cypher: str
    params: dict[str, object]
    elapsedMs: float
    rawPaths: int
    uniqueCycles: int


class MatchResponse(BaseModel):
    startListing: ListingView
    requestedSize: int
    status: str
    message: str
    cycles: list[MatchCycleView]
    gapHints: list[GapHintView]
    queryMeta: QueryMetaView


class IntegrityRuleResult(BaseModel):
    ruleId: str
    name: str
    passed: bool
    violationCount: int
    samples: list[str] = Field(default_factory=list)


class IntegrityReport(BaseModel):
    ok: bool
    checkedAt: str
    counts: dict[str, int]
    rules: list[IntegrityRuleResult]
    constraints: list[str]


class DemoResetRequest(BaseModel):
    force: bool = False


class DemoScenarioRequest(BaseModel):
    scenario: Literal["default", "before_bing", "two_cycle_bonus", "panorama"]
