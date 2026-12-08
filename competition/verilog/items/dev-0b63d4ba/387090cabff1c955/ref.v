module cell_729e9e (
    input [4:0] code_in,
    output [4:0] code_out
);
  assign code_out = {
    (^code_in[4:4]),
    (^code_in[4:3]),
    (^code_in[4:2]),
    (^code_in[4:1]),
    (^code_in[4:0])
  };
endmodule
