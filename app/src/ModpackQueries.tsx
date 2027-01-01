import { gql, useQuery, UseQueryArgs } from 'urql';
import type { GetModpacksQuery } from './gql/graphql';

export type ModpackData = GetModpacksQuery['modpacks'][number];

export type ModpackListData = GetModpacksQuery;

export const GET_MODPACKS = gql`
  query GetModpacks($search: String, $page: Int) {
    modpacks(search: $search, page: $page) {
      categories
      downloadCount
      id
      name
      summary
      thumbnailUrl
    }
  }
`;

export const useGetModpacksQuery = (args?: UseQueryArgs) => {
  return useQuery<ModpackListData>({
    ...args,
    query: GET_MODPACKS,
  });
};
