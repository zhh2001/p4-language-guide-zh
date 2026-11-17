#include "tcp_options.p4"

parser TcpOptionsParser(packet_in b,
                        out Tcp_option_stack vec,
                        in bit<32> optionsSizeInBytes);

package TcpOptionsCheck(TcpOptionsParser p);

TcpOptionsCheck(Tcp_option_parser()) main;
