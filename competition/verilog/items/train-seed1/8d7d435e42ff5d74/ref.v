module path_b329af (
    input clk,
    input rst,
    input en,
    input load,
    input [7:0] din,
    output reg [7:0] q
);
  always @(posedge clk) begin
    if (rst) q <= 8'd128;
    else if (load) q <= din;
    else if (en) q <= {q[0], q[7:1]} ^ ({8{q[0]}} & 8'b01100000);
  end
endmodule
