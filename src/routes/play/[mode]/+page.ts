import { error } from '@sveltejs/kit';
import type { Mode } from '#lib/set.ts';
import type { EntryGenerator, PageLoad } from './$types';

export const entries: EntryGenerator = () => [{ mode: 'easy' }, { mode: 'normal' }];

export const load: PageLoad = ({ params }) => {
	if (params.mode !== 'easy' && params.mode !== 'normal') error(404, 'No such game');
	return { mode: params.mode as Mode };
};
