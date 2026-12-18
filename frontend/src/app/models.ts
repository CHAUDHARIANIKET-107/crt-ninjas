export interface ImpactSummary {
  overall_impact_level: string;
  impacted_entity_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
}

export interface Regulation {
  id: string;
  title: string;
  summary?: string;
  source?: string;
  jurisdiction?: string;
  issuing_body?: string;
  regulation_type?: string;
  effective_date?: string;
  url?: string;
  status?: string;
  topics?: string[];
  impact_summary?: ImpactSummary;
  created_at?: string;
}

export interface Section {
  id: string;
  order: number;
  heading: string;
  text: string;
  is_obligation: boolean;
  topic?: string;
  obligation_summary?: string;
}

export interface ImpactEdge {
  id: string;
  regulation_id: string;
  section_id: string;
  section_heading: string;
  entity_id: string;
  entity_name: string;
  entity_type: string;
  similarity?: number;
  impacts: boolean;
  impact_level: string;
  impact_score: number;
  change_type: string;
  rationale: string;
  affected_aspects: string[];
}

export interface ActionItem {
  id: string;
  regulation_id: string;
  entity_id: string;
  entity_name: string;
  title: string;
  description: string;
  priority: string;
  owner_role: string;
  action_type: string;
  status: string;
  assignee: string;
  notes: string;
  created_at?: string;
}

export interface RegulationDetail {
  regulation: Regulation;
  sections: Section[];
  impact_edges: ImpactEdge[];
  actions: ActionItem[];
}

export interface BankEntity {
  id: string;
  name: string;
  type: string;
  domain?: string;
  description: string;
}
