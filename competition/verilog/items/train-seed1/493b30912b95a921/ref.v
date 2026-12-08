module core_294aef (
    input clk,
    input rst,
    input en,
    output reg [8:0] q
);
  always @(posedge clk) begin
    if (rst) q <= 9'd35;
    else if (en) q <= {q[0], q[8:1]} ^ ({9{q[0]}} & 9'b000000001);
  end
endmodule
