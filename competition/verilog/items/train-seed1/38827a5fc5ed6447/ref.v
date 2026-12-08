module path_0a84af (
    input clk,
    input rst,
    input en,
    input load,
    input [8:0] din,
    output reg [8:0] q
);
  always @(posedge clk) begin
    if (rst) q <= 9'd23;
    else if (load) q <= din;
    else if (en) q <= {q[7:0], q[8]} ^ ({9{q[8]}} & 9'b001000000);
  end
endmodule
