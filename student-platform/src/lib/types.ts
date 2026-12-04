/** Shapes returned by the Spring Boot API (see backend docs/api/API-REFERENCE.md). */

export type Role = "STUDENT" | "CUSTOMER" | "ADMIN";

export interface User {
  id: string;
  fullName: string;
  email: string;
  role: Role;
  enabled: boolean;
}

export interface StudentProfile {
  id: string;
  university: string;
  programme: string;
  yearOfStudy: number | null;
  studentNumber: string | null;
  phone: string | null;
  createdAt: string;
  updatedAt: string;
}

export type ProjectStatus = "PLANNING" | "IN_PROGRESS" | "COMPLETED" | "ARCHIVED";

export type ProjectStage =
  | "TOPIC_SELECTION"
  | "PROPOSAL"
  | "LITERATURE_REVIEW"
  | "METHODOLOGY"
  | "IMPLEMENTATION"
  | "WRITING"
  | "REVIEW"
  | "DEFENSE_PREPARATION"
  | "SUBMISSION";

export type MilestoneStatus = "PENDING" | "IN_PROGRESS" | "COMPLETED";

export interface Project {
  id: string;
  title: string;
  description: string | null;
  researchArea: string | null;
  supervisorName: string | null;
  deadline: string | null;
  status: ProjectStatus;
  currentStage: ProjectStage | null;
  progressPercent: number;
  createdAt: string;
  updatedAt: string;
}

export interface Milestone {
  id: string;
  stage: ProjectStage;
  status: MilestoneStatus;
  createdAt: string;
  updatedAt: string;
}

export interface ProgressEntry {
  id: string;
  stage: ProjectStage;
  percentComplete: number;
  note: string | null;
  description: string | null;
  activities: string | null;
  milestoneStatus: MilestoneStatus | null;
  createdAt: string;
}

export type DocumentType = "PROPOSAL" | "THESIS_DRAFT" | "REFERENCE" | "DATA" | "PRESENTATION" | "OTHER";

export interface ProjectDocument {
  id: string;
  type: DocumentType;
  fileName: string;
  contentType: string;
  sizeBytes: number;
  description: string | null;
  createdAt: string;
}

export type DefenseCategory = "GENERAL" | "METHODOLOGY" | "LITERATURE" | "RESULTS" | "IMPLEMENTATION" | "OTHER";

export interface DefenseQuestion {
  id: string;
  question: string;
  answer: string | null;
  category: DefenseCategory;
  prepared: boolean;
  createdAt: string;
  updatedAt: string;
}

/** Report produced by the AI research engine (see ai-service/docs/AI-SERVICE.md). */
export type SimilarityLevel = "low" | "moderate" | "high" | "insufficient_data";
export type SourceStatus = "ok" | "no_results" | "rate_limited" | "unavailable";

export interface SourceReport {
  provider: string;
  status: SourceStatus;
  papersFound: number;
  message: string;
}

export interface RelatedPaper {
  title: string;
  authors: string[];
  year: number | null;
  venue: string | null;
  doi: string | null;
  url: string | null;
  sources: string[];
  citationCount: number | null;
  similarityScore: number;
  sharedTerms: string[];
  basis: "title_and_abstract" | "title_only";
  /** Relevance classification assigned by the AI engine. */
  relevanceClassification?: "directly_relevant" | "partially_relevant" | "not_relevant";
  /** Combined relevance score (0..1) from context + keyword evidence. */
  relevanceScore?: number;
  /** Description-aware context score (0..1). */
  contextScore?: number;
  /** Match confidence: high | medium | low -- how confidently the classification is supported. */
  matchConfidence?: "high" | "medium" | "low";
  /** Context terms from the student's description that the paper discusses. */
  evidenceTerms?: string[];
  /** Human-readable explanation of why it was classified this way. */
  relevanceExplanation?: string;
  evidenceLevel?: "title_only" | "abstract_available" | "full_text_available" | "full_text_analyzed";
  evidenceProvenance?: {
    evidenceLevel: "title_only" | "abstract_available" | "full_text_available" | "full_text_analyzed";
    sourceSection: string;
    supportingText: string;
    sourceIdentifier: string;
    extractionStatus: string;
    limitation: string;
  };
  technicalTransferability?: {
    applicable: boolean;
    score: number;
    explanation: string;
    adaptationRequirements: string;
    limitations: string;
  };
}

export interface GapEvidence {
  text: string;
  papers: { title: string; year: number | null; url: string | null }[];
}

export interface InnovationQuery {
  query: string;
  angle: string;
  reason: string;
}

export interface InnovationPlatform {
  searchQueries: InnovationQuery[];
  hashtags: string[];
  searchUrl: string;
}

export interface InnovationDiscovery {
  generationStatus: "generated" | "empty" | "failed";
  projectContext: {
    problemDomain: string;
    mainProblem: string;
    intendedFunction: string;
  };
  platforms: Partial<Record<"youtube" | "tiktok" | "instagram" | "facebook" | "github", InnovationPlatform>>;
  generatedAt: string;
  metadata: {
    descriptionProvided: boolean;
    generationMethod: string;
    externalDiscoveryPerformed: boolean;
    queryCount: number;
  };
}

export interface GapSuggestion {
  type: string;
  title: string;
  description: string;
  evidence: GapEvidence[];
  confidence: "low" | "medium";
}

export interface ResearchReport {
  generatedAt: string;
  retrieved: {
    queries: string[];
    sources: SourceReport[];
    rawProviderResults: number;
    parsedRecords?: number;
    uniquePapers: number;
    papersWithAbstract: number;
    classifiedPapers?: number;
    papersWithoutAbstract?: number;
    titleOnlyPapers?: number;
    abstractAvailablePapers?: number;
    fullTextAvailablePapers?: number;
    fullTextAnalyzedPapers?: number;
    directlyRelevant: number;
    partiallyRelevant: number;
    notRelevant: number;
    papersWithInsufficientEvidence?: number;
    relatedWorksIncluded?: number;
    gapAnalysisPapers?: number;
    relatedWork: RelatedPaper[];
    /** Full audit trail: every classified paper with category and explanation. */
    audit?: {
      title: string;
      authors: string[];
      year: number | null;
      venue: string | null;
      doi: string | null;
      url: string | null;
      sources: string[];
      category: "directly_relevant" | "partially_relevant" | "not_relevant";
      score: number;
      contextScore: number;
      matchConfidence: "high" | "medium" | "low";
      basis: "title_and_abstract" | "title_only";
      explanation: string;
      evidenceTerms: string[];
      hasAbstract: boolean;
    }[];
  };
  analysis: {
    keywords: { term: string; score: number; kind: string; inTitle: boolean }[];
    similarity: {
      level: SimilarityLevel;
      maxScore: number;
      papersCompared: number;
      papersWithAbstract: number;
      explanation: string;
      disclaimer: string;
    };
    gapAnalysis: {
      establishedResearch: string[];
      explicitLimitations: string[];
      inferredOpportunities: string[];
      insufficientEvidence: string[];
      supportingPapers: Record<string, string[]>;
      caveat: string;
    };
    relatedWorksSynthesis?: {
      narrative: string;
      directlyRelevant: {
        title: string;
        authors: string[];
        year: number | null;
        venue: string | null;
        doi: string | null;
        url: string | null;
        sources: string[];
        citationCount: number | null;
        similarityScore: number;
        sharedTerms: string[];
        evidenceTerms: string[];
        matchConfidence?: "high" | "medium" | "low";
        relevanceClassification?: "directly_relevant" | "partially_relevant" | "not_relevant";
        relevanceScore: number;
        contextScore: number;
        relevanceExplanation: string;
        basis: "title_and_abstract" | "title_only";
      }[];
      partiallyRelevant: {
        title: string;
        authors: string[];
        year: number | null;
        venue: string | null;
        doi: string | null;
        url: string | null;
        sources: string[];
        citationCount: number | null;
        similarityScore: number;
        sharedTerms: string[];
        evidenceTerms: string[];
        matchConfidence?: "high" | "medium" | "low";
        relevanceClassification?: "directly_relevant" | "partially_relevant" | "not_relevant";
        relevanceScore: number;
        contextScore: number;
        relevanceExplanation: string;
        basis: "title_and_abstract" | "title_only";
      }[];
      papersDiscussed: number;
      papersWithAbstract: number;
      limitationNote?: string;
    };
    overallGapAnalysis?: {
      establishedResearch: string[];
      explicitLimitations: string[];
      inferredOpportunities: string[];
      insufficientEvidence: string[];
      insufficientlyAddressed?: string[];
      supportingPapers: Record<string, string[]>;
      caveat: string;
    };
    noveltyAssessment?: {
      conclusion: string;
      evidenceStatus: "insufficient" | "limited" | "comparative";
      caveat: string;
      isNumericalScore: boolean;
      dimensions: {
        dimension: string;
        assessment: string;
        evidence: string[];
        uncertainty: string;
      }[];
    };
    relatedTerms: { term: string; papersMentioning: number }[];
    alternativeTitles: { title: string; rationale: string }[];
  };
  methodology: string[];
  notices: string[];
}

export interface AnalysisSummary {
  id: string;
  projectTitle: string;
  similarityLevel: SimilarityLevel;
  papersFound: number;
  createdAt: string;
}

export interface AnalysisDetail extends AnalysisSummary {
  report: ResearchReport;
}

export interface SavedSource {
  id: string;
  title: string;
  authors: string | null;
  year: number | null;
  venue: string | null;
  doi: string | null;
  url: string | null;
  provider: string | null;
  note: string | null;
  createdAt: string;
}

export interface LoginResult {
  user: User;
}
