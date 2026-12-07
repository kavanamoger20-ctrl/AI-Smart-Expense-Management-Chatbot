export const FINANCE_QUERY_KEYS = [
  ["balance"],
  ["transactions"],
  ["summary"],
  ["insights"],
  ["budgets"],
  ["survival"],
  ["savings-goals"],
  ["savings-suggestions"],
  ["categories"],
  ["notifications"],
];

export function invalidateAllFinanceQueries(queryClient) {
  return Promise.all(
    FINANCE_QUERY_KEYS.map((key) => queryClient.invalidateQueries({ queryKey: key }))
  );
}
