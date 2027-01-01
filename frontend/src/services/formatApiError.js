export function formatApiError(value, fallback) {
  if (typeof value === 'string') return value || fallback;
  if (Array.isArray(value)) {
    return value.map((item) => {
      if (typeof item === 'string') return item;
      const location = Array.isArray(item?.loc) ? item.loc.filter((part) => part !== 'body').join('.') : '';
      return [location, item?.msg || JSON.stringify(item)].filter(Boolean).join(': ');
    }).join('; ') || fallback;
  }
  if (value && typeof value === 'object') return value.message || value.msg || JSON.stringify(value);
  return fallback;
}
