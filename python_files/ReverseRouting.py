import pandas as pd
import requests
import networkx as nx
import json
from itertools import islice
import numpy as np
import matplotlib.pyplot as plt


def read_file(file_name, index_col=None, file_type=None, sheet_name=None):
    """
    :param file_name: complete name of file along with directory path
    :param index_col: column number to be used as index for the dataframe
    :param file_type: extension of the file for e.g. 'xlsx' or 'csv' , THIS FUNCTION READ CSV OR XSLX FILES ONLY
    :param sheet_name: name of sheet in case of 'xlsx' file type
    :return: this function reads the file_name and return dataframe
    """
    try:
        df = None
        if file_type is None:
            df = pd.read_csv(file_name, index_col=index_col)
        elif file_type == "xlsx":
            df = pd.read_excel(file_name, sheet_name=sheet_name)
        return df
    except Exception as e:
        return "Invalid type of file ", e


def read_config():
    """
    :return: json object of all data of config file
    """
    try:
        with open("C:\\Users\\Shikhar\\OneDrive - IIT Kanpur\\Desktop\\Shikhar\\Important Documents\\Ecom Express"
                  "\\Internship Project\\Reverse Routing Project v6\\config_files\\config.json") as file:
            data = json.load(file)
            return data
    except Exception as e:
        return e


def get_distance_osrm(source_lat, source_long, destination_lat, destination_long):
    """
    Parameters
    ----------
    source_lat : latitude of the source
    source_long : longitude of the source
    destination_lat : latitude of the destination
    destination_long : longitude of the destination
    returns road distance between source and destination
    """
    try:
        source_cord = str(source_long) + ',' + str(source_lat)
        destination_cord = str(destination_long) + ',' + str(destination_lat)
        url = 'http://router.project-osrm.org/route/v1/driving/' + source_cord + ';' + destination_cord + \
              '?steps=true'
        req = requests.get(url)
        response = req.json()
        return response['routes'][0]['legs'][0]['distance'] / 1000  # "duration" : For returning duration
    except Exception as e:
        print("OSRM Connection Error:", e)


class ReverseRoute:

    def __init__(self):
        """
        Access necessary files
        Combined relevant columns of files into one dataframe to use further
        Position dictionary of hubs
        List of hubs to make network and list of hubs to exclude from network
        Child mother mapping dictionary
        Child hub and mother hub set
        Declared hub network graph and color code list of hubs
        """
        self.config_file = read_config()
        self.od_volume_filtered = pd.DataFrame()
        self.node_removal_list = list()  # List of nodes to remove from network
        self.hub_pos = dict()
        self.child_mother_dict = dict()
        self.child_hub_set, self.mother_hub_set = set(), set()

        # Reading necessary files
        self.od_volume = read_file(self.config_file['OD_VOLUME_FILE'])  # OD VOLUME
        self.hub_lat_long = read_file(self.config_file['GEOCODES_FILE'])  # HUB LAT LONG
        self.run_details = read_file(self.config_file['RUN_FILE'])
        self.vap_details = read_file(self.config_file['VAP_FILE'])
        self.distance_matrix = read_file(self.config_file['HUB_DISTANCE_MATRIX'], 0)  # HUBS DISTANCE MATRIX
        self.hub_mother_child_map = read_file(self.config_file['CHILD_MOTHER_MAPPING_FILE'])  # HUB MOTHER CHILD MAPPING
        self.vehicle_details = read_file(self.config_file['VEHICLE_FILE'])  # VEHICLE DETAILS
        self.run_details[self.config_file['RUN_VOLUME_COLUMN']] = \
            self.run_details[self.config_file['RUN_VOLUME_COLUMN']].replace(0, np.nan)
        self.run_details.dropna(axis=0, subset=[self.config_file['RUN_VOLUME_COLUMN']], inplace=True)

        # Combined run information to use later
        self.run_info = pd.DataFrame(columns=['unique_run_name', 'run_name', 'run_no', 'run_distance', 'vehicle_type',
                                              'number_of_vehicles', 'utilization', 'capacity', 'max_kms'])
        self.reverse_run_info = pd.DataFrame(columns=['forward_run', 'run_distance', 'vehicle_type',
                                                      'number_of_vehicles', 'utilization_fwd', 'capacity',
                                                      'reverse_run_algo', 'reverse_run_distance_algo',
                                                      'utilization_rev_algo', 'run_time_rev_algo',
                                                      'util_fwd - util_rev_algo', 'reverse_run_norm',
                                                      'reverse_run_distance_norm', 'utilization_rev_norm',
                                                      'util_fwd - util_rev_norm', 'util_rev_algo - util_rev_norm'])
        self.changed_reverse_run_info = pd.DataFrame(columns=['forward_run', 'run_distance', 'vehicle_type',
                                                              'number_of_vehicles', 'utilization_fwd', 'capacity',
                                                              'reverse_run_algo', 'reverse_run_distance_algo',
                                                              'utilization_rev_algo', 'run_time_rev_algo',
                                                              'util_fwd - util_rev_algo', 'reverse_run_norm',
                                                              'reverse_run_distance_norm', 'utilization_rev_norm',
                                                              'util_fwd - util_rev_norm',
                                                              'util_rev_algo - util_rev_norm'])
        self.utilization_details = pd.DataFrame(columns=['fwd_run', 'fwd_util', 'rev_run_algo', 'rev_util_algo',
                                                         'rev_run_norm', 'rev_util_norm', 'fwd_util-rev_util_algo',
                                                         'fwd_util-rev_util_norm', 'rev_util_algo-rev_util_norm'])
        self.changed_utilization_details = pd.DataFrame(columns=['fwd_run', 'fwd_util', 'rev_run_algo', 'rev_util_algo',
                                                                 'rev_run_norm', 'rev_util_norm',
                                                                 'fwd_util-rev_util_algo', 'fwd_util-rev_util_norm',
                                                                 'rev_util_algo-rev_util_norm'])
        self.run_info['run_name'] = list(self.run_details[self.config_file['RUN_NAME_COLUMN']])
        self.run_info['run_no'] = list(map(int, list(self.run_details[self.config_file['RUN_NUMBER_COLUMN']])))
        self.run_info['run_distance'] = list(self.run_details[self.config_file['RUN_DISTANCE_COLUMN']])
        self.run_info['vehicle_type'] = list(self.run_details[self.config_file['VEHICLES_ALLOTTED_SUMMARY_COLUMN']][i]
                                             [0:self.run_details[self.config_file['VEHICLES_ALLOTTED_SUMMARY_COLUMN']]
                                             [i].index('(') - 1:1]
                                             for i in self.run_details.index)
        self.run_info['number_of_vehicles'] = list(int(self.run_details[self.config_file['VEHICLES_ALLOTTED_SUMMARY_'
                                                                                         'COLUMN']][i]
                                                   [self.run_details[self.config_file['VEHICLES_ALLOTTED_SUMMARY_'
                                                                                      'COLUMN']][i].index('(') + 1:
                                                    self.run_details[self.config_file['VEHICLES_ALLOTTED_SUMMARY_'
                                                                                      'COLUMN']][i].index(')'):1])
                                                   for i in self.run_details.index)
        self.run_info['utilization'] = list(self.run_details[self.run_details[self.config_file['VEHICLES_ALLOTTED_'
                                                                                               'SUMMARY_COLUMN']][i]
                                                             [0:self.run_details[self.config_file['VEHICLES_ALLOTTED_'
                                                                                                  'SUMMARY_COLUMN']]
                                                             [i].index('(') - 1:1] +
                                                             self.config_file['LOAD_UTILIZATION_SUFFIX']][i]
                                            for i in self.run_details.index)
        self.run_info['capacity'] = list(self.run_details[self.run_details[self.config_file['VEHICLES_ALLOTTED_SUMMARY_'
                                                                                            'COLUMN']][i]
                                         [0:self.run_details[self.config_file['VEHICLES_ALLOTTED_SUMMARY_'
                                                                              'COLUMN']][i].index('(') - 1:1] +
                                                             self.config_file['CAPACITY_SUFFIX']][i]
                                         for i in self.run_details.index)
        self.run_info['capacity'] = pd.Series(map(int, self.run_info['capacity']))
        self.run_info['max_kms'] = list(self.vehicle_details.loc[self.vehicle_details
                                                                 [self.config_file['VEHICLE_TYPE_COLUMN']] == veh,
                                                                 self.config_file['MAX_ALLOWED_DISTANCE_COLUMN']].item()
                                        for veh in self.run_info['vehicle_type'])
        self.run_info['unique_run_name'] = self.run_info['run_name'] + "_" + pd.Series(map(str, self.run_info['run_no'])
                                                                                       )
        self.run_info.drop(['run_no', 'run_name'], axis=1, inplace=True)
        self.run_info.to_csv(self.config_file['FORWARD_RUN_FILE_ADDRESS'])

        # List of hubs to make network and list of hubs to exclude from network
        self.excluding_hubs = self.config_file['LIST_OF_HUBS_TO_EXCLUDE_FROM_NETWORK']
        self.hub_names = [self.hub_lat_long[self.config_file['HUB_CODE_COLUMN']][i] for i in self.hub_lat_long.index
                          if self.hub_lat_long[self.config_file['HUB_CODE_COLUMN']][i] not in self.excluding_hubs]

        # Position dictionary of hubs
        for hub in self.hub_names:
            hub_latitude = self.hub_lat_long.loc[self.hub_lat_long[self.config_file['HUB_CODE_COLUMN']] == hub,
                                                 self.config_file['HUB_LAT_COLUMN']].item()
            hub_longitude = self.hub_lat_long.loc[self.hub_lat_long[self.config_file['HUB_CODE_COLUMN']] == hub,
                                                  self.config_file['HUB_LONG_COLUMN']].item()
            self.hub_pos[hub] = (hub_longitude, hub_latitude)

        # Child mother mapping dictionary
        for hub in self.hub_names:
            try:
                self.child_mother_dict[hub] = self.hub_mother_child_map.loc[
                    self.hub_mother_child_map[self.config_file['HUB_NAME_COLUMN_IN_CHILD_MOTHER_MAPPING']] == hub,
                    self.config_file['REPORTING_TO_COLUMN_IN_CHILD_MOTHER_MAPPING']
                ].iloc[0]
            except Exception as e:
                print("error", e)
                self.child_mother_dict[hub] = hub

        # Child hub and mother hub set
        for key, value in self.child_mother_dict.items():
            if key == value:
                self.mother_hub_set.add(key)
            else:
                self.child_hub_set.add(key)

        # Declaring hubs network graph and color code for child and mother hub
        self.network = nx.DiGraph()
        self.network_copy = nx.DiGraph()
        self.color_map = list()  # Blue for child hub and Red for mother hub

    def network_of_hubs(self):
        """
        :return: make network of hubs and edges with distance and volume on edges >= threshold volume
        """
        # Adding mother hub to mother hub, child hub to its mother hub and mother hub to its child hub edges
        self.od_volume_filtered = self.od_volume.query("`source` not in @self.excluding_hubs and "
                                                       "`destination` not in @self.excluding_hubs and "
                                                       "`source` != `destination`")
        for (origin, destination, volume) in zip(self.od_volume_filtered['source'],
                                                 self.od_volume_filtered['destination'],
                                                 self.od_volume_filtered['volume']):
            mother_of_origin = self.child_mother_dict[origin]
            mother_of_destination = self.child_mother_dict[destination]
            if origin in self.child_hub_set:
                if (origin, mother_of_origin) in self.network.edges:
                    self.network.edges[origin, mother_of_origin]['volume'] += volume
                else:
                    self.network.add_edge(origin, mother_of_origin, volume=volume,
                                          distance=self.distance_matrix[mother_of_origin][origin])
            if destination in self.child_hub_set:
                if (mother_of_destination, destination) in self.network.edges:
                    self.network.edges[mother_of_destination, destination]['volume'] += volume
                else:
                    self.network.add_edge(mother_of_destination, destination, volume=volume,
                                          distance=self.distance_matrix[destination][mother_of_destination])
            if mother_of_origin == mother_of_destination:
                continue
            if (mother_of_origin, mother_of_destination) in self.network.edges:
                self.network.edges[mother_of_origin, mother_of_destination]['volume'] += volume
            else:
                self.network.add_edge(mother_of_origin, mother_of_destination, volume=volume,
                                      distance=self.distance_matrix[mother_of_destination][mother_of_origin])

        self.network_copy = nx.DiGraph(self.network)
        self.network_copy.add_nodes_from(self.hub_names)
        for hub1 in self.hub_names:
            for hub2 in self.hub_names:
                if hub1 == hub2:
                    continue
                if self.network_copy.has_edge(hub1, hub2):
                    continue
                self.network_copy.add_edge(hub1, hub2, volume=0, distance=self.distance_matrix[hub2][hub1])

        print("No of nodes before removal of edges = ", self.network.number_of_nodes())
        print("No of edges before removal of edges = ", self.network.number_of_edges())
        print("No of nodes in network_copy", self.network_copy.number_of_nodes())
        print("No of edges in network_copy", self.network_copy.number_of_edges())

        # Finding threshold_capacity for removal of edges
        edge_volume_dict = nx.get_edge_attributes(self.network, 'volume')
        q1 = np.quantile(list(edge_volume_dict.values()), 0.25)
        q3 = np.quantile(list(edge_volume_dict.values()), 0.75)
        evaluated_volume_list = list(filter(lambda vol: q1 - 1.5 * (q3 - q1) <= vol <= q3 + 1.5 * (q3 - q1),
                                     list(edge_volume_dict.values())))
        threshold_capacity = max(self.config_file['EDGES_REMOVAL_PERCENT_CAP'] * max(evaluated_volume_list),
                                 self.config_file['MIN_UTILIZATION_LOAD'])
        print("threshold capacity", threshold_capacity)

        # Removal of mother-mother edges based on threshold volume and nodes which has no edges
        edge_removal_list = list()
        for edge in self.network.edges:
            if edge[0] in self.mother_hub_set and edge[1] in self.mother_hub_set:
                if self.network.edges[edge[0], edge[1]]['volume'] < threshold_capacity:
                    edge_removal_list.append(edge)
        self.network.remove_edges_from(edge_removal_list)

        for node in self.network:
            if self.network.degree(node) == 0:
                self.node_removal_list.append(node)
        self.network.remove_nodes_from(self.node_removal_list)

        print("No of nodes after removal of edges = ", self.network.number_of_nodes())
        print("No of edges after removal of edges = ", self.network.number_of_edges())

        # Removing all edge volumes in network
        for edge in self.network.edges:
            self.network.edges[edge[0], edge[1]]['volume'] = 0

        # Finding the shortest path for each OD pair in od_volume_filtered dataframe and assigning volume on edges
        total_vol = 0
        serviced_vol = 0
        for (origin, destination, volume) in zip(self.od_volume_filtered['source'],
                                                 self.od_volume_filtered['destination'],
                                                 self.od_volume_filtered['volume']):
            total_vol += volume
            if origin not in self.network.nodes or destination not in self.network.nodes:
                continue
            try:
                shortest_path = nx.dijkstra_path(self.network, origin, destination, 'distance')
                serviced_vol += volume
                for i in range(len(shortest_path) - 1):
                    self.network.edges[shortest_path[i], shortest_path[i + 1]]['volume'] += volume
            except Exception as e:
                print("error", e)
                continue

        print("Total volume in od_volume_filtered = ", total_vol)
        print("Total volume whose OD pair shortest path is found = ", serviced_vol)

        # Again removing all mother-mother edges which have 0 volumes and nodes which has no edges
        edge_removal_list = list()
        for edge in self.network.edges:
            if edge[0] in self.mother_hub_set and edge[1] in self.mother_hub_set:
                if self.network.edges[edge[0], edge[1]]['volume'] == 0:
                    edge_removal_list.append(edge)
        self.network.remove_edges_from(edge_removal_list)

        for node in self.network:
            if self.network.degree(node) == 0:
                self.node_removal_list.append(node)
        self.network.remove_nodes_from(self.node_removal_list)

        print("No of nodes after removal of edges = ", self.network.number_of_nodes())
        print("No of edges after removal of edges = ", self.network.number_of_edges())

        # Color coding of hubs according to mother or child hub
        for hub in self.network:
            try:
                if self.hub_mother_child_map.loc[self.hub_mother_child_map['Hub'] == hub, 'Reporting To'].item() == hub:
                    self.color_map.append('red')  # Red for mother hub
                else:
                    self.color_map.append('blue')  # Blue for child hub
            except Exception as e:
                print("error", e)
                self.color_map.append('red')

    def get_util_on_normal_rev(self, unique_run_name):
        run_name = unique_run_name[0:unique_run_name.index('_'):1]
        number_of_vehicle = self.run_info.loc[self.run_info['unique_run_name'] == unique_run_name,
                                              'number_of_vehicles'].item()
        vehicle_capacity = self.run_info.loc[self.run_info['unique_run_name'] == unique_run_name, 'capacity'].item()
        utilization_fwd = self.run_info.loc[self.run_info['unique_run_name'] == unique_run_name, 'utilization'].item()
        actual_capacity = number_of_vehicle * vehicle_capacity
        run_list = run_name.split('-')
        run_list.reverse()
        rev_path = run_list
        rev_utilization = 0
        rev_path_length = self.path_length(rev_path, 'distance')
        for i in range(len(rev_path) - 1):
            edge = [rev_path[i], rev_path[i + 1]]
            try:
                edge_volume = self.network_copy.get_edge_data(edge[0], edge[1])['volume']
            except Exception as e:
                print("error", e)
                continue
            self.network_copy.edges[edge[0], edge[1]]['volume'] = max(0, edge_volume - actual_capacity)
            try:
                rev_utilization += (min(edge_volume, actual_capacity) * self.distance_matrix[edge[1]][edge[0]]) / \
                                   (actual_capacity * rev_path_length)
            except Exception as e:
                print("error", e)
                continue
        rev_utilization *= 100
        rev_utilization = round(rev_utilization, 3)
        edge_removal_list = list()
        for edge in self.network_copy.edges:
            if edge[0] in self.mother_hub_set and edge[1] in self.mother_hub_set:
                if self.network_copy.edges[edge[0], edge[1]]['volume'] == 0:
                    edge_removal_list.append(edge)
        self.network_copy.remove_edges_from(edge_removal_list)
        rev_path = '-'.join(rev_path)
        return rev_path, rev_path_length, rev_utilization, utilization_fwd - rev_utilization

    def get_reverse_path(self, unique_run_name):
        """
        :param unique_run_name: run name along with run number for ex - run_name = 'AGH-BH4_1'
        gives optimal reverse path, time, distance, utilization
        """
        rev_path_norm, rev_path_len_norm, rev_util_norm, util_diff_norm = self.get_util_on_normal_rev(unique_run_name)
        optimal_path = list()
        max_utilization = 0
        rev_utilization = 0
        optimal_path_length = 0
        run_time_rev = 0
        run_distance = round(self.run_info.loc[self.run_info['unique_run_name'] == unique_run_name, 'run_distance']
                             .item(), 3)
        number_of_vehicle = self.run_info.loc[self.run_info['unique_run_name'] == unique_run_name,
                                              'number_of_vehicles'].item()
        vehicle_capacity = self.run_info.loc[self.run_info['unique_run_name'] == unique_run_name, 'capacity'].item()
        vehicle_type = self.run_info.loc[self.run_info['unique_run_name'] == unique_run_name, 'vehicle_type'].item()
        run_name = unique_run_name[0:unique_run_name.index('_'):1]
        new_source = unique_run_name[unique_run_name.index('_') - self.config_file['NUMBER_OF_CHARACTER_IN_HUB_CODE']:
                                     unique_run_name.index('_'):1]
        new_destination = unique_run_name[0:self.config_file['NUMBER_OF_CHARACTER_IN_HUB_CODE']:1]
        actual_capacity = number_of_vehicle * vehicle_capacity
        utilization_fwd = self.run_info.loc[self.run_info['unique_run_name'] == unique_run_name, 'utilization'].item()
        run_list = run_name.split('-')
        run_time_fwd = self.path_total_time_fwd(run_list)
        if not eval(self.config_file['REVERSE_ROUTE_DISTANCE_LESS_THAN_VEHICLE_MAXIMUM_KMS']):
            threshold_distance = run_distance + min((self.config_file['REVERSE_DISTANCE_BOUND_PERCENTAGE'] *
                                                     run_distance), self.config_file['EXTRA_DISTANCE_ALLOWED'])
        else:
            threshold_distance = self.vehicle_details.loc[self.vehicle_details['vehicle_type'] == vehicle_type,
                                                          'max_kms'].item()
        threshold_run_time = run_time_fwd + self.config_file['REVERSE_RUN_TIME_PERCENT'] * run_time_fwd
        if eval(self.config_file['REVERSE_SAME_AS_FORWARD_RUN_IF_REVERSE_PATH_NOT_FOUND']):
            try:
                gen = nx.shortest_simple_paths(self.network, new_source, new_destination, weight='distance')
                path = list(islice(gen, 0, 1, 1))[0]
                while self.path_length(path, 'distance') <= threshold_distance and \
                        self.path_total_time_rev(path) <= threshold_run_time:
                    path_utilization = self.utilization(path, vehicle_capacity, number_of_vehicle)
                    if max_utilization < path_utilization:
                        max_utilization = path_utilization
                        optimal_path = path
                    path_ = list(islice(gen, 0, 1, 1))
                    if len(path_):
                        path = path_[0]
                    else:
                        break
                if max_utilization == 0:
                    optimal_path = [new_source, new_destination]
                    # try:
                    #     optimal_path = nx.dijkstra_path(self.network, new_source, new_destination, 'distance')
                    # except Exception as e:
                    #     print("error", e)
                    #     run_list.reverse()
                    #     optimal_path = run_list
                    #     run_list.reverse()
            except Exception as e:
                print("error", e)
                optimal_path = [new_source, new_destination]
                # try:
                #     optimal_path = nx.dijkstra_path(self.network, new_source, new_destination, 'distance')
                # except Exception as e:
                #     print("error", e)
                #     run_list.reverse()
                #     optimal_path = run_list
                #     run_list.reverse()
            run_list.reverse()
            optimal_path_length = self.path_length(optimal_path, 'distance')
            for i in range(len(optimal_path) - 1):
                edge = [optimal_path[i], optimal_path[i + 1]]
                try:
                    edge_volume = self.network.get_edge_data(edge[0], edge[1])['volume']
                except Exception as e:
                    print("error", e)
                    continue
                self.network.edges[edge[0], edge[1]]['volume'] = max(0, edge_volume - actual_capacity)
                try:
                    rev_utilization += (min(edge_volume, actual_capacity) * self.distance_matrix[edge[1]][edge[0]]) / \
                                   (actual_capacity * optimal_path_length)
                except Exception as e:
                    print("error", e)
                    continue
            rev_utilization *= 100
            rev_utilization = round(rev_utilization, 3)
            run_time_rev = self.path_total_time_rev(optimal_path)
            edge_removal_list = list()
            for edge in self.network.edges:
                if edge[0] in self.mother_hub_set and edge[1] in self.mother_hub_set:
                    if self.network.edges[edge[0], edge[1]]['volume'] == 0:
                        edge_removal_list.append(edge)
            self.network.remove_edges_from(edge_removal_list)
            optimal_path = '-'.join(optimal_path)
            if optimal_path.split('-') != run_list:
                self.changed_reverse_run_info.loc[len(self.reverse_run_info.index)] = [run_name, run_distance,
                                                                                       vehicle_type, number_of_vehicle,
                                                                                       utilization_fwd,
                                                                                       vehicle_capacity, optimal_path,
                                                                                       optimal_path_length,
                                                                                       rev_utilization, run_time_rev,
                                                                                       utilization_fwd -
                                                                                       rev_utilization, rev_path_norm,
                                                                                       rev_path_len_norm, rev_util_norm,
                                                                                       util_diff_norm,
                                                                                       rev_utilization - rev_util_norm]
                self.changed_utilization_details.loc[len(self.changed_utilization_details.index)] = \
                    [run_name, utilization_fwd, optimal_path, rev_utilization, rev_path_norm, rev_util_norm,
                     utilization_fwd - rev_utilization, utilization_fwd - rev_util_norm, rev_utilization - rev_util_norm
                     ]
            self.reverse_run_info.loc[len(self.reverse_run_info.index)] = [run_name, run_distance, vehicle_type,
                                                                           number_of_vehicle, utilization_fwd,
                                                                           vehicle_capacity, optimal_path,
                                                                           optimal_path_length, rev_utilization,
                                                                           run_time_rev,
                                                                           utilization_fwd - rev_utilization,
                                                                           rev_path_norm, rev_path_len_norm,
                                                                           rev_util_norm, util_diff_norm,
                                                                           rev_utilization - rev_util_norm]
            self.utilization_details.loc[len(self.utilization_details.index)] = \
                [run_name, utilization_fwd, optimal_path, rev_utilization, rev_path_norm, rev_util_norm,
                 utilization_fwd - rev_utilization, utilization_fwd - rev_util_norm, rev_utilization - rev_util_norm]
            # return optimal_path, rev_utilization, optimal_path_length, run_time_rev
        else:
            try:
                gen = nx.shortest_simple_paths(self.network, new_source, new_destination, weight='distance')
                path = list(islice(gen, 0, 1, 1))[0]
                while self.path_length(path, 'distance') <= threshold_distance and \
                        self.path_total_time_rev(path) <= threshold_run_time:
                    path_utilization = self.utilization(path, vehicle_capacity, number_of_vehicle)
                    if max_utilization < path_utilization:
                        max_utilization = path_utilization
                        optimal_path = path
                    path_ = list(islice(gen, 0, 1, 1))
                    if len(path_):
                        path = path_[0]
                    else:
                        break
                if max_utilization == 0:
                    print(f"No reverse path found between {new_source} and {new_destination} with positive utilization")
                    self.reverse_run_info.loc[len(self.reverse_run_info.index)] = [run_name, run_distance, vehicle_type,
                                                                                   number_of_vehicle, utilization_fwd,
                                                                                   vehicle_capacity, optimal_path,
                                                                                   optimal_path_length, rev_utilization,
                                                                                   run_time_rev,
                                                                                   utilization_fwd - rev_utilization,
                                                                                   rev_path_norm, rev_path_len_norm,
                                                                                   rev_util_norm, util_diff_norm,
                                                                                   rev_utilization - rev_util_norm]
                    self.utilization_details.loc[len(self.utilization_details.index)] = \
                        [run_name, utilization_fwd, optimal_path, rev_utilization, rev_path_norm, rev_util_norm,
                         utilization_fwd - rev_utilization, utilization_fwd - rev_util_norm,
                         rev_utilization - rev_util_norm]
                    # return optimal_path, rev_utilization, optimal_path_length, run_time_rev
            except Exception as e:
                print("error", e)
                print(f"No path found between {new_source} and {new_destination} in the network")
                self.reverse_run_info.loc[len(self.reverse_run_info.index)] = [run_name, run_distance, vehicle_type,
                                                                               number_of_vehicle, utilization_fwd,
                                                                               vehicle_capacity, optimal_path,
                                                                               optimal_path_length, rev_utilization,
                                                                               run_time_rev,
                                                                               utilization_fwd - rev_utilization,
                                                                               rev_path_norm, rev_path_len_norm,
                                                                               rev_util_norm, util_diff_norm,
                                                                               rev_utilization - rev_util_norm]
                self.utilization_details.loc[len(self.utilization_details.index)] = \
                    [run_name, utilization_fwd, optimal_path, rev_utilization, rev_path_norm, rev_util_norm,
                     utilization_fwd - rev_utilization, utilization_fwd - rev_util_norm, rev_utilization - rev_util_norm
                     ]
                # return optimal_path, rev_utilization, optimal_path_length, run_time_rev
            if len(optimal_path) != 0:
                optimal_path_length = self.path_length(optimal_path, 'distance')
                run_time_rev = self.path_total_time_rev(optimal_path)
                for i in range(len(optimal_path) - 1):
                    edge = [optimal_path[i], optimal_path[i + 1]]
                    edge_volume = self.network.get_edge_data(edge[0], edge[1])['volume']
                    self.network.edges[edge[0], edge[1]]['volume'] = max(0, edge_volume - actual_capacity)
                    rev_utilization += (min(edge_volume, actual_capacity) * self.distance_matrix[edge[1]][edge[0]]) / \
                                       (actual_capacity * optimal_path_length)
                optimal_path = '-'.join(optimal_path)
                run_list.reverse()
                if optimal_path.split('-') != run_list:
                    self.changed_reverse_run_info.loc[len(self.reverse_run_info.index)] = [run_name, run_distance,
                                                                                           vehicle_type,
                                                                                           number_of_vehicle,
                                                                                           utilization_fwd,
                                                                                           vehicle_capacity,
                                                                                           optimal_path,
                                                                                           optimal_path_length,
                                                                                           rev_utilization,
                                                                                           run_time_rev,
                                                                                           utilization_fwd -
                                                                                           rev_utilization,
                                                                                           rev_path_norm,
                                                                                           rev_path_len_norm,
                                                                                           rev_util_norm,
                                                                                           util_diff_norm,
                                                                                           rev_utilization -
                                                                                           rev_util_norm]
                    self.changed_utilization_details.loc[len(self.changed_utilization_details.index)] = \
                        [run_name, utilization_fwd, optimal_path, rev_utilization, rev_path_norm, rev_util_norm,
                         utilization_fwd - rev_utilization, utilization_fwd - rev_util_norm,
                         rev_utilization - rev_util_norm]
                self.reverse_run_info.loc[len(self.reverse_run_info.index)] = [run_name, run_distance, vehicle_type,
                                                                               number_of_vehicle, utilization_fwd,
                                                                               vehicle_capacity, optimal_path,
                                                                               optimal_path_length, rev_utilization,
                                                                               run_time_rev,
                                                                               utilization_fwd - rev_utilization,
                                                                               rev_path_norm, rev_path_len_norm,
                                                                               rev_util_norm, util_diff_norm,
                                                                               rev_utilization - rev_util_norm]
                self.utilization_details.loc[len(self.utilization_details.index)] = \
                    [run_name, utilization_fwd, optimal_path, rev_utilization, rev_path_norm, rev_util_norm,
                     utilization_fwd - rev_utilization, utilization_fwd - rev_util_norm, rev_utilization - rev_util_norm
                     ]
            # return optimal_path, rev_utilization, optimal_path_length, run_time_rev

    def utilization(self, path, vehicle_capacity, number_of_vehicle):
        """
        :param path: ordered list of nodes in a path, for ex - for path AGH-KPH-LKH, nodes = ['AGH', 'KPH', 'LKH']
        :param vehicle_capacity: capacity of the vehicle
        :param number_of_vehicle: number of vehicles
        :return: weighted utilization on the path
        """
        utilization = 0
        for index in range(len(path)-1):
            edge = [path[index], path[index+1]]
            try:
                edge_volume = self.network.get_edge_data(edge[0], edge[1])['volume']
            except Exception as e:
                print("error", e)
                continue
            edge_distance = self.path_length(edge, 'distance')
            path_distance = self.path_length(path, 'distance')
            utilization += (edge_volume * edge_distance) / (vehicle_capacity * path_distance * number_of_vehicle)
        return utilization

    def path_length(self, path, weight):
        """
        :param path: ordered list of nodes in a path, for ex - for path AGH-KPH-LKH, nodes = ['AGH', 'KPH', 'LKH']
        :param weight: basis on which path length is to be found
        :return: length of the path
        """
        try:
            path_length = 0
            for index, node2 in enumerate(path[1:]):
                node1 = path[index]
                path_length += self.network[node1][node2][weight]
        except Exception as e:
            print("error", e)
            path_length = 0
            for i in range(len(path) - 1):
                try:
                    path_length += self.distance_matrix[path[i + 1]][path[i]]
                except Exception as e:
                    print("error", e)
                    path_length = 0
                    break
        return path_length

    def path_total_time_fwd(self, path):
        """
        :param path: ordered list of hubs in a path, for ex - for AGH-KPH-LKH, path = ['AGH', 'KPH', 'LKH']
        :return: total time on the path for forward run
        """
        run = '-'.join(path)
        total_run_time = 0
        if len(path) == 0:
            return total_run_time
        number_of_hops = len(path) - 2
        for ind, hub2 in enumerate(path[1:]):
            hub1 = path[ind]
            try:
                total_run_time += self.vap_details.loc[self.vap_details['run_name'] ==
                                                       run].loc[self.vap_details['from'] == hub1, 'leg_time'].iloc[0]
            except Exception as e:
                print("error", e)
                try:
                    total_run_time += (self.distance_matrix[hub2][hub1]) / self.config_file['AVERAGE_SPEED_OF_VEHICLE']
                except Exception as e:
                    print("error", e)
                    print(f"Either {hub1} or {hub2} lat long are missing")
        total_run_time += self.config_file['COOLING_TIME_AT_HOP'] * number_of_hops
        total_run_time = round(total_run_time, 1)
        return total_run_time

    def path_total_time_rev(self, path):
        """
        :param path: ordered list of hubs in a path, for ex - for AGH-KPH-LKH, path = ['AGH', 'KPH', 'LKH']
        :return: total time on the path for reverse run
        """
        total_run_time = 0
        if len(path) == 0:
            return total_run_time
        number_of_hops = len(path) - 2
        for ind, hub2 in enumerate(path[1:]):
            hub1 = path[ind]
            try:
                total_run_time += (self.distance_matrix[hub2][hub1]) / self.config_file['AVERAGE_SPEED_OF_VEHICLE']
            except Exception as e:
                print("error", e)
                print(f"Either {hub1} or {hub2} lat long are missing")
        total_run_time += self.config_file['COOLING_TIME_AT_HOP'] * number_of_hops
        total_run_time = round(total_run_time, 1)
        return total_run_time

    def exporting_reverse_route_to_csv(self):
        """
        :return: finds reverse route for each run and export the reverse route to csv file
        """
        self.network_of_hubs()
        nx.draw(self.network, self.hub_pos, node_color=self.color_map, with_labels=True, node_size=100,
                edge_color='lime', width=0.4)
        # nx.draw_networkx_nodes(ex.network, ex.hub_pos, node_color=ex.color_map, node_size=100)
        plt.show()

        for unique_run in self.run_info['unique_run_name']:
            self.get_reverse_path(unique_run)

        self.reverse_run_info.to_csv(self.config_file['REVERSE_FILE_ADDRESS'])
        self.changed_reverse_run_info.to_csv(self.config_file['CHANGED_REVERSE_FILE_ADDRESS'])
        self.utilization_details.to_csv(self.config_file['UTILIZATION_FILE_ADDRESS'])
        self.changed_utilization_details.to_csv(self.config_file['CHANGED_UTILIZATION_FILE_ADDRESS'])

    # Not used
    def distance_matrix(self):
        """
        :return: distance matrix containing distance from each hub to each hub in the form of list of lists
        """
        i = 1
        try:
            dist_matrix = list()
            for hub1 in self.hub_names:
                dist_list = list()
                hub1_latitude, hub1_longitude = self.hub_pos[hub1][1], self.hub_pos[hub1][0]
                for hub2 in self.hub_names:
                    print(i)
                    i += 1
                    hub2_latitude, hub2_longitude = self.hub_pos[hub2][1], self.hub_pos[hub2][0]
                    distance = get_distance_osrm(hub1_latitude, hub1_longitude, hub2_latitude, hub2_longitude)
                    dist_list.append(distance)
                dist_matrix.append(dist_list)
            return dist_matrix
        except Exception as e:
            return e
