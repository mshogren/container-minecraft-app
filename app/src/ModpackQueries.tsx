import { gql, useQuery, UseQueryArgs } from 'urql';
import type { ModpacksQuery } from './gql/graphql';

export type ModpackData = ModpacksQuery['modpacks'][number];

export type ModpackListData = ModpacksQuery;

export const GET_MODPACKS = gql`
  query Modpacks($search: String, $page: Int) {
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
