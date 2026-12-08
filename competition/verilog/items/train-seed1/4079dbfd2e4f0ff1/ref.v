module core_279792 (
    input clk,
    input rst_n,
    input en,
    input load,
    input [3:0] din,
    output reg [3:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 4'd12;
    else if (load) q <= din;
    else if (en) q <= {q[0], q[3:1]} ^ ({4{q[0]}} & 4'b0101);
  end
endmodule
