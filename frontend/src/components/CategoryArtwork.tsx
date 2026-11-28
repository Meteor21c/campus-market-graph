import {
  Armchair, Backpack, BookOpen, Calculator, Keyboard, LampDesk, Package,
  Router, Trophy, Wrench,
} from 'lucide-react';

const artwork = {
  ELEC: Router,
  BOOK: BookOpen,
  STUDY: Calculator,
  LIFE: LampDesk,
  SPORT: Trophy,
  DIGI: Keyboard,
  CLOTH: Backpack,
  TOOL: Wrench,
  DORM: Armchair,
};

export function CategoryArtwork({ code }: { code: string }) {
  const category = Object.prototype.hasOwnProperty.call(artwork, code) ? code as keyof typeof artwork : 'OTHER';
  const Icon = category === 'OTHER' ? Package : artwork[category];
  return (
    <div className={`category-art category-art--${category.toLowerCase()}`} aria-hidden="true">
      <Icon strokeWidth={1.4} />
    </div>
  );
}
