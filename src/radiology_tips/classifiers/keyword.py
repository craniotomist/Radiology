"""키워드 기반 분류기"""

import re
from typing import Optional

from .base import BaseClassifier
from ..models import ClassificationResult, DISEASE_ENTITIES, Subspecialty


# 키워드 매핑: 키워드 -> (subspecialty, disease_entity)
KEYWORD_MAP: dict[str, tuple[str, str]] = {
    # === CHEST ===
    "폐렴": ("chest", "pneumonia"),
    "pneumonia": ("chest", "pneumonia"),
    "폐암": ("chest", "lung_cancer"),
    "lung cancer": ("chest", "lung_cancer"),
    "폐결핵": ("chest", "tuberculosis"),
    "결핵": ("chest", "tuberculosis"),
    "tb": ("chest", "tuberculosis"),
    "tuberculosis": ("chest", "tuberculosis"),
    "기흉": ("chest", "pneumothorax"),
    "pneumothorax": ("chest", "pneumothorax"),
    "흉수": ("chest", "pleural_effusion"),
    "pleural effusion": ("chest", "pleural_effusion"),
    "폐색전": ("chest", "pulmonary_embolism"),
    "pe": ("chest", "pulmonary_embolism"),
    "pulmonary embolism": ("chest", "pulmonary_embolism"),
    "copd": ("chest", "copd"),
    "만성폐쇄성": ("chest", "copd"),
    "폐기종": ("chest", "emphysema"),
    "emphysema": ("chest", "emphysema"),
    "간질성폐질환": ("chest", "interstitial_lung_disease"),
    "ild": ("chest", "interstitial_lung_disease"),
    "폐결절": ("chest", "lung_nodule"),
    "lung nodule": ("chest", "lung_nodule"),
    "폐부종": ("chest", "pulmonary_edema"),
    "pulmonary edema": ("chest", "pulmonary_edema"),
    "무기폐": ("chest", "atelectasis"),
    "atelectasis": ("chest", "atelectasis"),
    "흡인": ("chest", "aspiration"),
    "aspiration": ("chest", "aspiration"),
    "코로나": ("chest", "covid19"),
    "covid": ("chest", "covid19"),
    "대동맥박리": ("chest", "aortic_dissection"),
    "aortic dissection": ("chest", "aortic_dissection"),
    "종격동": ("chest", "mediastinal_mass"),
    "mediastinum": ("chest", "mediastinal_mass"),

    # === ABDOMEN ===
    "간종괴": ("abdomen", "liver_mass"),
    "liver mass": ("abdomen", "liver_mass"),
    "간암": ("abdomen", "hcc"),
    "hcc": ("abdomen", "hcc"),
    "hepatocellular": ("abdomen", "hcc"),
    "간전이": ("abdomen", "liver_metastasis"),
    "liver metastasis": ("abdomen", "liver_metastasis"),
    "지방간": ("abdomen", "fatty_liver"),
    "fatty liver": ("abdomen", "fatty_liver"),
    "간경화": ("abdomen", "cirrhosis"),
    "cirrhosis": ("abdomen", "cirrhosis"),
    "췌장암": ("abdomen", "pancreatic_cancer"),
    "pancreatic cancer": ("abdomen", "pancreatic_cancer"),
    "췌장염": ("abdomen", "pancreatitis"),
    "pancreatitis": ("abdomen", "pancreatitis"),
    "담석": ("abdomen", "gallstone"),
    "gallstone": ("abdomen", "gallstone"),
    "담낭염": ("abdomen", "cholecystitis"),
    "cholecystitis": ("abdomen", "cholecystitis"),
    "담관암": ("abdomen", "cholangiocarcinoma"),
    "cholangiocarcinoma": ("abdomen", "cholangiocarcinoma"),
    "신세포암": ("abdomen", "renal_cell_carcinoma"),
    "rcc": ("abdomen", "renal_cell_carcinoma"),
    "renal cell": ("abdomen", "renal_cell_carcinoma"),
    "신낭종": ("abdomen", "renal_cyst"),
    "renal cyst": ("abdomen", "renal_cyst"),
    "수신증": ("abdomen", "hydronephrosis"),
    "hydronephrosis": ("abdomen", "hydronephrosis"),
    "부신종괴": ("abdomen", "adrenal_mass"),
    "adrenal mass": ("abdomen", "adrenal_mass"),
    "부신선종": ("abdomen", "adrenal_adenoma"),
    "adrenal adenoma": ("abdomen", "adrenal_adenoma"),
    "장폐색": ("abdomen", "bowel_obstruction"),
    "ileus": ("abdomen", "bowel_obstruction"),
    "bowel obstruction": ("abdomen", "bowel_obstruction"),
    "충수염": ("abdomen", "appendicitis"),
    "appendicitis": ("abdomen", "appendicitis"),
    "게실염": ("abdomen", "diverticulitis"),
    "diverticulitis": ("abdomen", "diverticulitis"),
    "크론": ("abdomen", "crohn_disease"),
    "crohn": ("abdomen", "crohn_disease"),
    "궤양성대장염": ("abdomen", "ulcerative_colitis"),
    "ulcerative colitis": ("abdomen", "ulcerative_colitis"),
    "난소낭종": ("abdomen", "ovarian_cyst"),
    "ovarian cyst": ("abdomen", "ovarian_cyst"),
    "난소암": ("abdomen", "ovarian_cancer"),
    "ovarian cancer": ("abdomen", "ovarian_cancer"),
    "자궁근종": ("abdomen", "uterine_fibroid"),
    "fibroid": ("abdomen", "uterine_fibroid"),
    "복수": ("abdomen", "ascites"),
    "ascites": ("abdomen", "ascites"),
    "복부대동맥류": ("abdomen", "aaa"),
    "aaa": ("abdomen", "aaa"),
    "장간막허혈": ("abdomen", "mesenteric_ischemia"),
    "mesenteric ischemia": ("abdomen", "mesenteric_ischemia"),
    "비장열상": ("abdomen", "spleen_laceration"),
    "spleen laceration": ("abdomen", "spleen_laceration"),
    "림프절": ("abdomen", "lymphadenopathy"),
    "lymphadenopathy": ("abdomen", "lymphadenopathy"),

    # === NEURO ===
    "뇌졸중": ("neuro", "stroke"),
    "stroke": ("neuro", "stroke"),
    "뇌경색": ("neuro", "ischemic_stroke"),
    "ischemic stroke": ("neuro", "ischemic_stroke"),
    "뇌출혈": ("neuro", "hemorrhagic_stroke"),
    "hemorrhagic stroke": ("neuro", "hemorrhagic_stroke"),
    "ich": ("neuro", "hemorrhagic_stroke"),
    "뇌종양": ("neuro", "brain_tumor"),
    "brain tumor": ("neuro", "brain_tumor"),
    "교모세포종": ("neuro", "glioblastoma"),
    "gbm": ("neuro", "glioblastoma"),
    "glioblastoma": ("neuro", "glioblastoma"),
    "수막종": ("neuro", "meningioma"),
    "meningioma": ("neuro", "meningioma"),
    "뇌전이": ("neuro", "brain_metastasis"),
    "brain metastasis": ("neuro", "brain_metastasis"),
    "수두증": ("neuro", "hydrocephalus"),
    "hydrocephalus": ("neuro", "hydrocephalus"),
    "다발성경화증": ("neuro", "ms"),
    "ms": ("neuro", "ms"),
    "multiple sclerosis": ("neuro", "ms"),
    "알츠하이머": ("neuro", "alzheimer"),
    "alzheimer": ("neuro", "alzheimer"),
    "파킨슨": ("neuro", "parkinson"),
    "parkinson": ("neuro", "parkinson"),
    "동맥류": ("neuro", "aneurysm"),
    "aneurysm": ("neuro", "aneurysm"),
    "avm": ("neuro", "avm"),
    "동정맥기형": ("neuro", "avm"),
    "경막하출혈": ("neuro", "sdh"),
    "sdh": ("neuro", "sdh"),
    "경막외출혈": ("neuro", "edh"),
    "edh": ("neuro", "edh"),
    "지주막하출혈": ("neuro", "sah"),
    "sah": ("neuro", "sah"),
    "뇌농양": ("neuro", "brain_abscess"),
    "brain abscess": ("neuro", "brain_abscess"),
    "뇌염": ("neuro", "encephalitis"),
    "encephalitis": ("neuro", "encephalitis"),
    "뇌막염": ("neuro", "meningitis"),
    "meningitis": ("neuro", "meningitis"),
    "척추종양": ("neuro", "spine_tumor"),
    "spine tumor": ("neuro", "spine_tumor"),
    "디스크": ("neuro", "disc_herniation"),
    "hivd": ("neuro", "disc_herniation"),
    "disc herniation": ("neuro", "disc_herniation"),
    "척추관협착": ("neuro", "spinal_stenosis"),
    "spinal stenosis": ("neuro", "spinal_stenosis"),
    "척수압박": ("neuro", "cord_compression"),
    "cord compression": ("neuro", "cord_compression"),

    # === MSK ===
    "골절": ("msk", "fracture"),
    "fracture": ("msk", "fracture"),
    "골관절염": ("msk", "osteoarthritis"),
    "osteoarthritis": ("msk", "osteoarthritis"),
    "류마티스관절염": ("msk", "rheumatoid_arthritis"),
    "rheumatoid arthritis": ("msk", "rheumatoid_arthritis"),
    "골수염": ("msk", "osteomyelitis"),
    "osteomyelitis": ("msk", "osteomyelitis"),
    "화농성관절염": ("msk", "septic_arthritis"),
    "septic arthritis": ("msk", "septic_arthritis"),
    "골종양": ("msk", "bone_tumor"),
    "bone tumor": ("msk", "bone_tumor"),
    "골육종": ("msk", "osteosarcoma"),
    "osteosarcoma": ("msk", "osteosarcoma"),
    "골전이": ("msk", "metastasis_bone"),
    "bone metastasis": ("msk", "metastasis_bone"),
    "무혈성괴사": ("msk", "avascular_necrosis"),
    "avn": ("msk", "avascular_necrosis"),
    "avascular necrosis": ("msk", "avascular_necrosis"),
    "건파열": ("msk", "tendon_tear"),
    "tendon tear": ("msk", "tendon_tear"),
    "인대파열": ("msk", "ligament_tear"),
    "ligament tear": ("msk", "ligament_tear"),
    "전방십자인대": ("msk", "acl_tear"),
    "acl": ("msk", "acl_tear"),
    "반월상연골": ("msk", "meniscus_tear"),
    "meniscus tear": ("msk", "meniscus_tear"),
    "회전근개": ("msk", "rotator_cuff_tear"),
    "rotator cuff": ("msk", "rotator_cuff_tear"),
    "손목터널": ("msk", "carpal_tunnel"),
    "carpal tunnel": ("msk", "carpal_tunnel"),
    "연부조직종괴": ("msk", "soft_tissue_mass"),
    "soft tissue mass": ("msk", "soft_tissue_mass"),
    "지방종": ("msk", "lipoma"),
    "lipoma": ("msk", "lipoma"),
    "육종": ("msk", "sarcoma"),
    "sarcoma": ("msk", "sarcoma"),
    "피로골절": ("msk", "stress_fracture"),
    "stress fracture": ("msk", "stress_fracture"),

    # === BREAST ===
    "유방암": ("breast", "breast_cancer"),
    "breast cancer": ("breast", "breast_cancer"),
    "dcis": ("breast", "dcis"),
    "관상피내암": ("breast", "dcis"),
    "섬유선종": ("breast", "fibroadenoma"),
    "fibroadenoma": ("breast", "fibroadenoma"),
    "유방낭종": ("breast", "breast_cyst"),
    "breast cyst": ("breast", "breast_cyst"),
    "엽상종양": ("breast", "phyllodes"),
    "phyllodes": ("breast", "phyllodes"),
    "유두종": ("breast", "papilloma"),
    "papilloma": ("breast", "papilloma"),
    "지방괴사": ("breast", "fat_necrosis"),
    "fat necrosis": ("breast", "fat_necrosis"),
    "여성형유방": ("breast", "gynecomastia"),
    "gynecomastia": ("breast", "gynecomastia"),
    "유방보형물": ("breast", "breast_implant"),
    "breast implant": ("breast", "breast_implant"),
    "액와림프절": ("breast", "axillary_lymph_node"),
    "axillary lymph node": ("breast", "axillary_lymph_node"),
    "염증성유방암": ("breast", "inflammatory_breast_cancer"),
    "inflammatory breast cancer": ("breast", "inflammatory_breast_cancer"),

    # === HEAD_NECK ===
    "갑상선결절": ("head_neck", "thyroid_nodule"),
    "thyroid nodule": ("head_neck", "thyroid_nodule"),
    "갑상선암": ("head_neck", "thyroid_cancer"),
    "thyroid cancer": ("head_neck", "thyroid_cancer"),
    "갑상선유두암": ("head_neck", "papillary_thyroid_cancer"),
    "papillary thyroid": ("head_neck", "papillary_thyroid_cancer"),
    "부갑상선선종": ("head_neck", "parathyroid_adenoma"),
    "parathyroid adenoma": ("head_neck", "parathyroid_adenoma"),
    "침샘종양": ("head_neck", "salivary_gland_tumor"),
    "salivary gland tumor": ("head_neck", "salivary_gland_tumor"),
    "이하선종양": ("head_neck", "parotid_tumor"),
    "parotid tumor": ("head_neck", "parotid_tumor"),
    "비인두암": ("head_neck", "nasopharyngeal_cancer"),
    "nasopharyngeal cancer": ("head_neck", "nasopharyngeal_cancer"),
    "후두암": ("head_neck", "laryngeal_cancer"),
    "laryngeal cancer": ("head_neck", "laryngeal_cancer"),
    "구강암": ("head_neck", "oral_cancer"),
    "oral cancer": ("head_neck", "oral_cancer"),
    "경부림프절": ("head_neck", "neck_lymph_node"),
    "neck lymph node": ("head_neck", "neck_lymph_node"),
    "새열낭종": ("head_neck", "branchial_cleft_cyst"),
    "branchial cleft cyst": ("head_neck", "branchial_cleft_cyst"),
    "갑상설관낭종": ("head_neck", "thyroglossal_duct_cyst"),
    "thyroglossal duct cyst": ("head_neck", "thyroglossal_duct_cyst"),

    # === EMERGENCY ===
    "외상": ("emergency", "trauma"),
    "trauma": ("emergency", "trauma"),
    "다발성외상": ("emergency", "polytrauma"),
    "polytrauma": ("emergency", "polytrauma"),
    "대동맥손상": ("emergency", "aortic_injury"),
    "aortic injury": ("emergency", "aortic_injury"),
    "실질장기손상": ("emergency", "solid_organ_injury"),
    "solid organ injury": ("emergency", "solid_organ_injury"),
    "장손상": ("emergency", "bowel_injury"),
    "bowel injury": ("emergency", "bowel_injury"),
    "이물질": ("emergency", "foreign_body"),
    "foreign body": ("emergency", "foreign_body"),
    "급성복증": ("emergency", "acute_abdomen"),
    "acute abdomen": ("emergency", "acute_abdomen"),
    "위장관출혈": ("emergency", "gi_bleeding"),
    "gi bleeding": ("emergency", "gi_bleeding"),
    "대동맥류파열": ("emergency", "ruptured_aaa"),
    "ruptured aaa": ("emergency", "ruptured_aaa"),
    "자궁외임신": ("emergency", "ectopic_pregnancy"),
    "ectopic pregnancy": ("emergency", "ectopic_pregnancy"),
    "고환염전": ("emergency", "testicular_torsion"),
    "testicular torsion": ("emergency", "testicular_torsion"),
    "난소염전": ("emergency", "ovarian_torsion"),
    "ovarian torsion": ("emergency", "ovarian_torsion"),
    "천공": ("emergency", "perforated_viscus"),
    "perforation": ("emergency", "perforated_viscus"),

    # === INTERVENTION ===
    "색전술": ("intervention", "embolization"),
    "embolization": ("intervention", "embolization"),
    "tace": ("intervention", "tace"),
    "간동맥화학색전술": ("intervention", "tace"),
    "고주파열치료": ("intervention", "rfa"),
    "rfa": ("intervention", "rfa"),
    "마이크로파소작술": ("intervention", "mwa"),
    "mwa": ("intervention", "mwa"),
    "생검": ("intervention", "biopsy"),
    "biopsy": ("intervention", "biopsy"),
    "배액술": ("intervention", "drainage"),
    "drainage": ("intervention", "drainage"),
    "스텐트": ("intervention", "stent"),
    "stent": ("intervention", "stent"),
    "혈관성형술": ("intervention", "angioplasty"),
    "angioplasty": ("intervention", "angioplasty"),
    "혈전제거술": ("intervention", "thrombectomy"),
    "thrombectomy": ("intervention", "thrombectomy"),
    "혈전용해술": ("intervention", "thrombolysis"),
    "thrombolysis": ("intervention", "thrombolysis"),
    "포트삽입": ("intervention", "port_insertion"),
    "port": ("intervention", "port_insertion"),
    "picc": ("intervention", "picc"),
    "신루술": ("intervention", "nephrostomy"),
    "nephrostomy": ("intervention", "nephrostomy"),
    "담도배액": ("intervention", "biliary_drainage"),
    "biliary drainage": ("intervention", "biliary_drainage"),
    "척추성형술": ("intervention", "vertebroplasty"),
    "vertebroplasty": ("intervention", "vertebroplasty"),

    # === NUCLEAR ===
    "pet": ("nuclear", "pet_ct"),
    "pet-ct": ("nuclear", "pet_ct"),
    "fdg": ("nuclear", "fdg_uptake"),
    "fdg uptake": ("nuclear", "fdg_uptake"),
    "골스캔": ("nuclear", "bone_scan"),
    "bone scan": ("nuclear", "bone_scan"),
    "갑상선스캔": ("nuclear", "thyroid_scan"),
    "thyroid scan": ("nuclear", "thyroid_scan"),
    "신장스캔": ("nuclear", "renal_scan"),
    "renal scan": ("nuclear", "renal_scan"),
    "환기관류": ("nuclear", "v_q_scan"),
    "v/q scan": ("nuclear", "v_q_scan"),
    "mibg": ("nuclear", "mibg"),
    "옥트레오타이드": ("nuclear", "octreotide"),
    "octreotide": ("nuclear", "octreotide"),
    "psma": ("nuclear", "psma"),
    "감시림프절": ("nuclear", "sentinel_lymph_node"),
    "sentinel lymph node": ("nuclear", "sentinel_lymph_node"),
    "부갑상선스캔": ("nuclear", "parathyroid_scan"),
    "parathyroid scan": ("nuclear", "parathyroid_scan"),

    # === CARDIAC ===
    "관상동맥질환": ("cardiac", "coronary_artery_disease"),
    "cad": ("cardiac", "coronary_artery_disease"),
    "coronary artery disease": ("cardiac", "coronary_artery_disease"),
    "심근경색": ("cardiac", "myocardial_infarction"),
    "mi": ("cardiac", "myocardial_infarction"),
    "myocardial infarction": ("cardiac", "myocardial_infarction"),
    "심근병증": ("cardiac", "cardiomyopathy"),
    "cardiomyopathy": ("cardiac", "cardiomyopathy"),
    "심낭삼출": ("cardiac", "pericardial_effusion"),
    "pericardial effusion": ("cardiac", "pericardial_effusion"),
    "심장종양": ("cardiac", "cardiac_tumor"),
    "cardiac tumor": ("cardiac", "cardiac_tumor"),
    "판막질환": ("cardiac", "valvular_disease"),
    "valvular disease": ("cardiac", "valvular_disease"),
    "대동맥판협착": ("cardiac", "aortic_stenosis"),
    "aortic stenosis": ("cardiac", "aortic_stenosis"),
    "승모판역류": ("cardiac", "mitral_regurgitation"),
    "mitral regurgitation": ("cardiac", "mitral_regurgitation"),
    "선천성심장병": ("cardiac", "congenital_heart"),
    "congenital heart": ("cardiac", "congenital_heart"),
    "심장ct": ("cardiac", "cardiac_ct"),
    "cardiac ct": ("cardiac", "cardiac_ct"),
    "심장mri": ("cardiac", "cardiac_mri"),
    "cardiac mri": ("cardiac", "cardiac_mri"),

    # === GENITOURINARY ===
    "전립선암": ("genitourinary", "prostate_cancer"),
    "prostate cancer": ("genitourinary", "prostate_cancer"),
    "방광암": ("genitourinary", "bladder_cancer"),
    "bladder cancer": ("genitourinary", "bladder_cancer"),
    "고환암": ("genitourinary", "testicular_cancer"),
    "testicular cancer": ("genitourinary", "testicular_cancer"),
    "신장암": ("genitourinary", "renal_cancer"),
    "renal cancer": ("genitourinary", "renal_cancer"),
    "요관결석": ("genitourinary", "ureteral_stone"),
    "ureteral stone": ("genitourinary", "ureteral_stone"),
    "방광결석": ("genitourinary", "bladder_stone"),
    "bladder stone": ("genitourinary", "bladder_stone"),
    "전립선비대": ("genitourinary", "bph"),
    "bph": ("genitourinary", "bph"),
    "전립선염": ("genitourinary", "prostatitis"),
    "prostatitis": ("genitourinary", "prostatitis"),
    "방광염": ("genitourinary", "cystitis"),
    "cystitis": ("genitourinary", "cystitis"),
    "요도협착": ("genitourinary", "urethral_stricture"),
    "urethral stricture": ("genitourinary", "urethral_stricture"),
    "정계정맥류": ("genitourinary", "varicocele"),
    "varicocele": ("genitourinary", "varicocele"),
    "음낭수종": ("genitourinary", "hydrocele"),
    "hydrocele": ("genitourinary", "hydrocele"),

    # === PEDIATRIC ===
    "신경모세포종": ("pediatric", "neuroblastoma"),
    "neuroblastoma": ("pediatric", "neuroblastoma"),
    "윌름스종양": ("pediatric", "wilms_tumor"),
    "wilms tumor": ("pediatric", "wilms_tumor"),
    "소아뇌종양": ("pediatric", "pediatric_brain_tumor"),
    "pediatric brain tumor": ("pediatric", "pediatric_brain_tumor"),
    "백혈병": ("pediatric", "leukemia"),
    "leukemia": ("pediatric", "leukemia"),
    "림프종": ("pediatric", "lymphoma"),
    "lymphoma": ("pediatric", "lymphoma"),
    "유문협착": ("pediatric", "pyloric_stenosis"),
    "pyloric stenosis": ("pediatric", "pyloric_stenosis"),
    "장중첩": ("pediatric", "intussusception"),
    "intussusception": ("pediatric", "intussusception"),
    "고관절이형성": ("pediatric", "hip_dysplasia"),
    "hip dysplasia": ("pediatric", "hip_dysplasia"),
    "아동학대": ("pediatric", "child_abuse"),
    "child abuse": ("pediatric", "child_abuse"),
    "괴사성장염": ("pediatric", "nec"),
    "nec": ("pediatric", "nec"),
    "신생아호흡곤란": ("pediatric", "rds"),
    "rds": ("pediatric", "rds"),
    "태변흡인": ("pediatric", "meconium_aspiration"),
    "meconium aspiration": ("pediatric", "meconium_aspiration"),
    "낭성섬유증": ("pediatric", "cystic_fibrosis"),
    "cystic fibrosis": ("pediatric", "cystic_fibrosis"),
}

# Modality 키워드
MODALITY_KEYWORDS: dict[str, list[str]] = {
    "CT": ["ct", "컴퓨터단층촬영", "씨티", "computed tomography"],
    "MRI": ["mri", "자기공명영상", "엠알아이", "magnetic resonance"],
    "US": ["us", "ultrasound", "초음파", "소노", "sono"],
    "XR": ["xr", "x-ray", "x선", "엑스레이", "단순촬영", "plain film", "chest pa", "cxr"],
    "PET": ["pet", "pet-ct", "petct", "양전자방출단층촬영"],
    "Mammography": ["유방촬영", "mammography", "mammo", "맘모"],
    "Fluoroscopy": ["투시", "fluoroscopy", "ugis", "dcbe", "vcug"],
    "Angiography": ["혈관조영", "angiography", "angio", "dsa"],
}


class KeywordClassifier(BaseClassifier):
    """키워드 기반 분류기"""

    def __init__(self):
        # 키워드를 길이 역순으로 정렬 (긴 키워드 먼저 매칭)
        self.sorted_keywords = sorted(
            KEYWORD_MAP.keys(),
            key=lambda x: len(x),
            reverse=True,
        )

    def classify(self, text: str) -> ClassificationResult:
        """텍스트에서 키워드를 찾아 분류"""
        text_lower = text.lower()

        subspecialty = None
        disease_entity = None
        confidence = 0.0

        # 키워드 검색
        for keyword in self.sorted_keywords:
            if keyword.lower() in text_lower:
                subspec, disease = KEYWORD_MAP[keyword]
                subspecialty = Subspecialty(subspec)
                disease_entity = disease
                confidence = 0.8 if len(keyword) > 5 else 0.6
                break

        # 분류 실패 시 기본값
        if subspecialty is None:
            subspecialty = Subspecialty.UNKNOWN
            disease_entity = "unknown"
            confidence = 0.0

        # Modality 추출
        modality = self._extract_modality(text_lower)

        # 태그 추출
        tags = self._extract_tags(text_lower)

        return ClassificationResult(
            subspecialty=subspecialty,
            disease_entity=disease_entity,
            confidence=confidence,
            reasoning=f"Keyword match: '{text[:50]}...'",
            suggested_tags=tags,
            suggested_modality=modality,
        )

    def _extract_modality(self, text: str) -> Optional[str]:
        """텍스트에서 영상 기법 추출"""
        for modality, keywords in MODALITY_KEYWORDS.items():
            for kw in keywords:
                if kw in text:
                    return modality
        return None

    def _extract_tags(self, text: str) -> list[str]:
        """텍스트에서 태그 추출"""
        tags = []

        # 일반적인 태그 키워드
        tag_keywords = {
            "감별진단": "ddx",
            "differential": "ddx",
            "ddx": "ddx",
            "주의": "caution",
            "pitfall": "pitfall",
            "함정": "pitfall",
            "꿀팁": "pearl",
            "pearl": "pearl",
            "진단기준": "criteria",
            "criteria": "criteria",
            "staging": "staging",
            "병기": "staging",
            "해부학": "anatomy",
            "anatomy": "anatomy",
            "프로토콜": "protocol",
            "protocol": "protocol",
            "artifact": "artifact",
            "아티팩트": "artifact",
            "정상변이": "normal_variant",
            "normal variant": "normal_variant",
        }

        for keyword, tag in tag_keywords.items():
            if keyword in text and tag not in tags:
                tags.append(tag)

        return tags

    def is_available(self) -> bool:
        """항상 사용 가능"""
        return True
