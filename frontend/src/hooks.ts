import { useCallback, useEffect, useState } from "react";

export function useAsync<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const reload = useCallback(() => {
    setLoading(true);
    setError(null);
    fn().then(setData).catch((e: Error) => setError(e.message)).finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(reload, [reload]);
  return { data, error, loading, reload, setData };
}

export const SKILL_LABELS: Record<string, string> = {
  python: "Python", sql: "SQL", data_modeling: "Data Modeling", airflow: "Airflow", spark: "Spark", dbt: "dbt",
  git: "Git", ssis: "SSIS (legacy)", observability: "Observability", incident_mgmt: "Incident Mgmt",
  stakeholder_mgmt: "Stakeholder Mgmt", system_design: "System Design", mentoring: "Mentoring",
  code_review: "Code Review", project_planning: "Project Planning", java: "Java", spring_boot: "Spring Boot",
  aws_fundamentals: "AWS Fundamentals", aws_bedrock: "Amazon Bedrock", prompt_engineering: "Prompt Engineering",
  rag: "RAG", api_design: "API Design",
};
export const skill = (s: string) => SKILL_LABELS[s] ?? s;

export const TRACK_LABEL: Record<string, string> = {
  onboarding: "New-Hire Onboarding", promotion: "Internal Promotion", poc_shift: "Work-Stack / PoC Shift",
};

export const fmtDate = (d?: string | null) =>
  d ? new Date(d + "T00:00:00").toLocaleDateString("en-GB", { day: "2-digit", month: "short" }) : "–";
