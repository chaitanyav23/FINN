import { NetworkView } from '@/components/NetworkView';

export default async function NetworkPage({
  searchParams,
}: {
  searchParams: Promise<{ mode?: string; target?: string }>;
}) {
  const sp = await searchParams;
  return (
    <NetworkView
      initialMode={sp.mode || 'executive'}
      initialTarget={sp.target || 'Anshula Kant'}
    />
  );
}
