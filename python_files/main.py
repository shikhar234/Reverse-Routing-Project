from ReverseRouting import ReverseRoute
import networkx as nx
import matplotlib.pyplot as plt

ex = ReverseRoute()
ex.network_of_hubs()
nx.draw(ex.network, ex.hub_pos, node_color=ex.color_map, with_labels=True, node_size=100, edge_color='lime', width=0.4)
# nx.draw_networkx_nodes(ex.network, ex.hub_pos, node_color=ex.color_map, node_size=100)
plt.show()
ReverseRoute().exporting_reverse_route_to_csv()
