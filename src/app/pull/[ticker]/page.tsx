import { PullCompanyView } from '@/components/PullCompanyView';

export default async function PullTickerPage({
  params,
}: {
  params: Promise<{ ticker: string }>;
}) {
  const { ticker } = await params;
  return <PullCompanyView ticker={decodeURIComponent(ticker)} />;
}
