from app.services.aeo_checks.direct_answer import DirectAnswerCheck
from app.services.aeo_checks.htag_hierarchy import HTagHierarchyCheck
from app.services.aeo_checks.readability import ReadabilityCheck

ALL_CHECKS = [DirectAnswerCheck(), HTagHierarchyCheck(), ReadabilityCheck()]
