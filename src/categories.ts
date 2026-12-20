export const categories: Record<string, string> = {
  profile_badge: "Значки профиля",
  avatar_accessory: "Аксессуары для аватара",
  profile_title: "Титулы профиля",
  profile_background: "Фоны профиля",
  effect_2d: "Визуальные эффекты",
  avatar_frame: "Рамки аватара",
  profile_theme: "Темы профиля",
  avatar: "Аватары",
  badge: "Значки",
  sticker_pack: "Наборы стикеров",
  merch: "Мерч",
  physical: "Физические товары",
}
export const categoryName = (code: string) => (Object.hasOwn(categories, code) ? categories[code] : code)
