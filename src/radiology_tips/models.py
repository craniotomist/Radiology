"""데이터 모델 정의"""

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class Subspecialty(str, Enum):
    """영상의학과 세부 전공 분류"""

    CHEST = "chest"  # 흉부영상의학
    ABDOMEN = "abdomen"  # 복부영상의학
    NEURO = "neuro"  # 신경영상의학
    MSK = "msk"  # 근골격영상의학
    BREAST = "breast"  # 유방영상의학
    HEAD_NECK = "head_neck"  # 두경부영상의학
    PEDIATRIC = "pediatric"  # 소아영상의학
    EMERGENCY = "emergency"  # 응급영상의학
    INTERVENTION = "intervention"  # 인터벤션영상의학
    NUCLEAR = "nuclear"  # 핵의학영상
    CARDIAC = "cardiac"  # 심장영상의학
    GENITOURINARY = "genitourinary"  # 비뇨생식기영상의학
    UNKNOWN = "unknown"  # 분류 불가

    @classmethod
    def get_korean_name(cls, value: str) -> str:
        """영어 값을 한글 이름으로 변환"""
        names = {
            "chest": "흉부",
            "abdomen": "복부",
            "neuro": "신경",
            "msk": "근골격",
            "breast": "유방",
            "head_neck": "두경부",
            "pediatric": "소아",
            "emergency": "응급",
            "intervention": "인터벤션",
            "nuclear": "핵의학",
            "cardiac": "심장",
            "genitourinary": "비뇨생식기",
            "unknown": "미분류",
        }
        return names.get(value, "미분류")


# 각 subspecialty별 주요 disease entity 정의
DISEASE_ENTITIES: dict[str, list[str]] = {
    "chest": [
        "pneumonia", "lung_cancer", "tuberculosis", "pneumothorax", "pleural_effusion",
        "pulmonary_embolism", "copd", "emphysema", "interstitial_lung_disease", "bronchiectasis",
        "lung_nodule", "mediastinal_mass", "pulmonary_edema", "atelectasis", "aspiration",
        "covid19", "sarcoidosis", "mesothelioma", "pulmonary_hypertension", "aortic_dissection",
    ],
    "abdomen": [
        "liver_mass", "hcc", "liver_metastasis", "fatty_liver", "cirrhosis",
        "pancreatic_cancer", "pancreatitis", "gallstone", "cholecystitis", "cholangiocarcinoma",
        "renal_cell_carcinoma", "renal_cyst", "hydronephrosis", "adrenal_mass", "adrenal_adenoma",
        "bowel_obstruction", "appendicitis", "diverticulitis", "crohn_disease", "ulcerative_colitis",
        "ovarian_cyst", "ovarian_cancer", "uterine_fibroid", "endometriosis", "ascites",
        "aaa", "mesenteric_ischemia", "spleen_laceration", "lymphadenopathy",
    ],
    "neuro": [
        "stroke", "ischemic_stroke", "hemorrhagic_stroke", "brain_tumor", "glioblastoma",
        "meningioma", "brain_metastasis", "hydrocephalus", "ms", "alzheimer",
        "parkinson", "aneurysm", "avm", "sdh", "edh",
        "sah", "brain_abscess", "encephalitis", "meningitis", "spine_tumor",
        "disc_herniation", "spinal_stenosis", "cord_compression", "myelopathy",
    ],
    "msk": [
        "fracture", "osteoarthritis", "rheumatoid_arthritis", "osteomyelitis", "septic_arthritis",
        "bone_tumor", "osteosarcoma", "metastasis_bone", "avascular_necrosis", "tendon_tear",
        "ligament_tear", "acl_tear", "meniscus_tear", "rotator_cuff_tear", "carpal_tunnel",
        "soft_tissue_mass", "lipoma", "sarcoma", "myositis", "stress_fracture",
    ],
    "breast": [
        "breast_cancer", "dcis", "lcis", "fibroadenoma", "breast_cyst",
        "phyllodes", "papilloma", "fat_necrosis", "gynecomastia", "breast_implant",
        "axillary_lymph_node", "inflammatory_breast_cancer", "paget_disease",
    ],
    "head_neck": [
        "thyroid_nodule", "thyroid_cancer", "papillary_thyroid_cancer", "parathyroid_adenoma",
        "salivary_gland_tumor", "parotid_tumor", "nasopharyngeal_cancer", "laryngeal_cancer",
        "oral_cancer", "sinonasal_tumor", "orbital_tumor", "temporal_bone_lesion",
        "neck_lymph_node", "branchial_cleft_cyst", "thyroglossal_duct_cyst",
    ],
    "pediatric": [
        "neuroblastoma", "wilms_tumor", "pediatric_brain_tumor", "leukemia", "lymphoma",
        "congenital_heart_disease", "pyloric_stenosis", "intussusception", "hip_dysplasia",
        "child_abuse", "nec", "rds", "meconium_aspiration", "cystic_fibrosis",
    ],
    "emergency": [
        "trauma", "polytrauma", "aortic_injury", "solid_organ_injury", "bowel_injury",
        "foreign_body", "acute_abdomen", "gi_bleeding", "ruptured_aaa", "ectopic_pregnancy",
        "testicular_torsion", "ovarian_torsion", "acute_cholecystitis", "perforated_viscus",
    ],
    "intervention": [
        "embolization", "tace", "rfa", "mwa", "biopsy",
        "drainage", "stent", "angioplasty", "thrombectomy", "thrombolysis",
        "port_insertion", "picc", "nephrostomy", "biliary_drainage", "vertebroplasty",
    ],
    "nuclear": [
        "pet_ct", "fdg_uptake", "bone_scan", "thyroid_scan", "renal_scan",
        "v_q_scan", "gi_bleeding_scan", "mibg", "octreotide", "psma",
        "sentinel_lymph_node", "parathyroid_scan",
    ],
    "cardiac": [
        "coronary_artery_disease", "myocardial_infarction", "cardiomyopathy", "pericardial_effusion",
        "cardiac_tumor", "valvular_disease", "aortic_stenosis", "mitral_regurgitation",
        "congenital_heart", "cardiac_ct", "cardiac_mri",
    ],
    "genitourinary": [
        "prostate_cancer", "bladder_cancer", "testicular_cancer", "renal_cancer",
        "ureteral_stone", "bladder_stone", "bph", "prostatitis", "cystitis",
        "urethral_stricture", "varicocele", "hydrocele",
    ],
}


class DiseaseEntity(BaseModel):
    """질환 분류"""

    code: str = Field(..., description="질환 코드 (예: pneumonia, lung_cancer)")
    name_en: str = Field(..., description="영문 질환명")
    name_kr: Optional[str] = Field(None, description="한글 질환명")
    subspecialty: Subspecialty = Field(..., description="소속 세부 전공")


class Tip(BaseModel):
    """판독 팁"""

    id: Optional[int] = Field(None, description="팁 ID")
    content: str = Field(..., description="팁 내용 (원문)")
    subspecialty: Subspecialty = Field(..., description="세부 전공")
    disease_entity: str = Field(..., description="질환 코드")
    tags: list[str] = Field(default_factory=list, description="추가 태그")
    modality: Optional[str] = Field(None, description="영상 기법 (CT, MRI, US, XR 등)")
    source: Optional[str] = Field(None, description="출처 (논문, 책, 경험 등)")
    created_at: datetime = Field(default_factory=datetime.now, description="생성 시간")
    updated_at: datetime = Field(default_factory=datetime.now, description="수정 시간")
    notion_page_id: Optional[str] = Field(None, description="Notion 페이지 ID")
    confidence: float = Field(default=1.0, description="분류 신뢰도 (0-1)")

    class Config:
        use_enum_values = True


class ClassificationResult(BaseModel):
    """분류 결과"""

    subspecialty: Subspecialty
    disease_entity: str
    confidence: float = Field(ge=0, le=1)
    reasoning: Optional[str] = None
    suggested_tags: list[str] = Field(default_factory=list)
    suggested_modality: Optional[str] = None
